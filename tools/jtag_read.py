"""Read SoC memory/registers over JTAG with the RISC-V IDE's OpenOCD (no GDB, no IDE).

Usage (plain python; run env.cmd / ". env.sh" first or set RISCV_IDE / OPENOCD):
  python jtag_read.py <project-folder> 0xF8015004 [--count 1] [--samples 1 --interval-ms 200]
  python jtag_read.py <project-folder> --gpio 0 [--samples 8 --interval-ms 100]   GPIO0 input/output/enable

Typical use: prove an LED pattern without looking at the board, e.g. --gpio 0 --samples 8 shows the
OUTPUT register counting. Sapphire GPIO registers: +0x00 INPUT, +0x04 OUTPUT, +0x08 OUTPUT_ENABLE
(driver/gpio.h); GPIO base addresses are in the BSP's soc.h (SYSTEM_GPIO_<n>_IO_CTRL).

OpenOCD comes from $OPENOCD, else <RISCV_IDE>/openocd/**, else the newest efinity-riscv-ide-*/openocd/** under
C:\\Efinity (Windows) or ~/efinity, /opt/efinity, /usr/local/efinity (Linux).
Configs come from the generated BSP: embedded_sw/<soc>/bsp/efinix/<bsp>/openocd/ftdi_<x>.cfg + debug_<x>.cfg
(x = ti for Titanium, tz for Topaz, none for Trion); OpenOCD runs inside the BSP folder so debug_*.cfg
finds cpu0.yaml. The CPU is halted for each sample and resumed (a few ms; timing-critical code may notice).
Needs the JTAG channel free: close IDE debug sessions and flash.py first. --tapid overrides the FPGA
JTAG ID (the cfg default is the Ti60's 0x10660A79).
Prints READ <addr> = <value> per word and JTAG PASS, or JTAG FAIL with OpenOCD's last lines.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from project import find, fw_glob, ide_dirs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("addr", nargs="?", type=lambda s: int(s, 0))
ap.add_argument("--count", type=int, default=1)
ap.add_argument("--gpio", type=int, default=None, help="read GPIO<n> INPUT, OUTPUT, OUTPUT_ENABLE")
ap.add_argument("--samples", type=int, default=1)
ap.add_argument("--interval-ms", type=int, default=200)
ap.add_argument("--tapid", default=None)
ap.add_argument("--no-halt", action="store_true", help="read without halting the CPU (may fail on some targets)")
a = ap.parse_args()

proj = Path(a.project).resolve()
p = find(proj)


def openocd_exe():
    exe = "openocd.exe" if os.name == "nt" else "openocd"
    if os.environ.get("OPENOCD") and Path(os.environ["OPENOCD"]).is_file():
        return Path(os.environ["OPENOCD"])
    roots = [d / "openocd" for d in ide_dirs()]
    for r in roots:
        hit = sorted(r.rglob(exe)) if r.is_dir() else []
        if hit:
            return hit[0]
    sys.exit("JTAG FAIL: OpenOCD not found; set RISCV_IDE (env.cmd / env.sh do) or OPENOCD=<path to openocd>")


ocd_dirs = fw_glob(proj, "bsp/efinix/*/openocd")
if not ocd_dirs:
    sys.exit("JTAG FAIL: no embedded_sw/*/bsp/efinix/*/openocd folder; generate the SoC first (gen_soc.cmd)")
ocd = ocd_dirs[0]
sfx = {"titanium": "_ti", "topaz": "_tz"}.get(p["FAMILY"].lower(), "")
cfgs = [ocd / f"ftdi{sfx}.cfg", ocd / f"debug{sfx}.cfg"]
for c in cfgs:
    if not c.is_file():
        sys.exit(f"JTAG FAIL: {c} missing")

words = []  # (address, label)
if a.gpio is not None:
    soc_h = fw_glob(proj, "bsp/efinix/*/include/soc.h")
    m = soc_h and re.search(rf"#define\s+SYSTEM_GPIO_{a.gpio}_IO_CTRL\s+(0x[0-9a-fA-F]+)", soc_h[0].read_text(errors="replace"))
    if not m:
        sys.exit(f"JTAG FAIL: SYSTEM_GPIO_{a.gpio}_IO_CTRL not in soc.h (GPIO{a.gpio} not in this SoC?)")
    base = int(m.group(1), 16)
    words = [(base, f"GPIO{a.gpio} INPUT"), (base + 4, f"GPIO{a.gpio} OUTPUT"), (base + 8, f"GPIO{a.gpio} OUTPUT_ENABLE")]
elif a.addr is not None:
    words = [(a.addr + 4 * i, "") for i in range(a.count)]
else:
    ap.error("give an address or --gpio N")

# debug*.cfg halts every core when it starts (4 on the Ti375 hard SoC), so every core has to be resumed, not only one
RESUME = "foreach t [target names] {catch {targets $t; resume}}"
cmds = ["init"] + ([RESUME] if a.no_halt else [])
for s in range(a.samples):
    if not a.no_halt:
        cmds.append("halt")
    cmds += [f"mdw {w:#x}" for w, _ in words]
    if not a.no_halt:
        cmds.append(RESUME)
    if s < a.samples - 1:
        cmds.append(f"sleep {a.interval_ms}")
cmds.append("shutdown")
args = [str(openocd_exe())]
if a.tapid:
    args += ["-c", f"set CPUTAPID {a.tapid}"]
for c in cfgs:
    args += ["-f", str(c)]
for c in cmds:
    args += ["-c", c]


def openocd(argv):
    r = subprocess.run(argv, cwd=str(ocd.parent), capture_output=True, text=True, timeout=60 + a.samples * a.interval_ms / 1000)
    return r.stdout + r.stderr


out = openocd(args)
if re.search(r"unable to open ftdi|no device found", out, re.I):
    # The BSP names the board "... Dev Board" for some kits whose USB name is "... Development Kit", and the other way round.
    m = re.search(r"^\s*(ftdi[ _]device_desc)\s+\"?([^\"\n]+?)\"?\s*$", cfgs[0].read_text(errors="replace"), re.M)
    base = m and re.sub(r"\s*(Dev Board|Development Kit)$", "", m.group(2))
    for name in ([f"{base} Development Kit", f"{base} Dev Board"] if m else []):
        if name == m.group(2):
            continue
        at = args.index(str(cfgs[0])) + 1  # right after ftdi*.cfg: debug*.cfg runs init itself, and then it is too late
        second = openocd(args[:at] + ["-c", f'{m.group(1)} "{name}"'] + args[at:])
        if not re.search(r"unable to open ftdi|no device found", second, re.I):  # board found: from here on its result counts
            print(f'NOTE: the board\'s USB name is "{name}", but {cfgs[0].name} says "{m.group(2)}". Firmware debugging with '
                  "that file needs the same correction, in a copy of it")
            out = second
            break
vals = re.findall(r"^(0x[0-9a-fA-F]+):\s+([0-9a-fA-F]{8})", out, re.M)
if not vals:
    print("\n".join(out.strip().splitlines()[-15:]))
    if a.no_halt and not re.search(r"unable to open ftdi|no device found", out, re.I):
        sys.exit("JTAG FAIL: the board was found, but this CPU cannot be read while it runs. Leave out --no-halt (each read "
                 "stops the CPU for a few ms)")
    sys.exit("JTAG FAIL: no memory read (JTAG busy? wrong board/TAP ID? design without the JTAG user TAP?)")
label = {w: l for w, l in words}
for i, (ad, v) in enumerate(vals):
    ad_i = int(ad, 16)
    sample = i // len(words)
    print(f"READ {ad_i:#010x} = 0x{v.upper()}" + (f"  {label[ad_i]}" if label.get(ad_i) else "")
          + (f"  (sample {sample})" if a.samples > 1 else ""))
print(f"JTAG PASS ({len(vals)} words, {Path(args[0]).name})")
