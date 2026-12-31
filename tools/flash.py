"""Combine bitstream + firmware, flash it, start the design and capture UART output.

Usage (Efinity python, after setup.bat / setup.sh; flash.cmd / flash.sh do both):
  flash.py <project-folder> <app> [--fw-addr 0x380000] [--expect TEXT] [--no-flash]
           [--mode auto|active|jtag_bridge] [--url URL] [--loader <bridge.bit>]
  flash.py <project-folder> <app> --reboot [--expect TEXT]   restart from flash, capture boot (no write);
                                                             without --expect it reuses the banner saved by
                                                             the last flash that passed --expect
  flash.py <project-folder> <app> --list-usb                 print the URLs ftdi_program accepts for --url

--reboot  active mode: a 256-byte read_flash holds CRESET_N low and releases it at the end, so the FPGA
          reconfigures from flash exactly as at power-up (bitstream and firmware). jtag_bridge mode: loads
          outflow/<name>.bit over JTAG; the SoC bootloader then reads the firmware from flash.
Boot check: BOOT SEEN only when the --expect text arrives on a port (other ports' traffic, e.g. COM6 UVC:
          text, never counts). A flash that passes --expect saves the port and text to outflow/boot_<app>.txt.
          Everything each port sent is saved unshortened to outflow/uart_<app>_<port>.log (exact bytes); the screen
          shows only the last 1500.
          A COM port held by another program (a uart.py capture, a terminal) makes the check fail with
          UART BLOCKED instead of reporting success. Exit codes: 0 pass, 1 boot text missing, 2 port blocked
          or pyserial missing (boot not checked).
--any-board  skip the check that the USB name of the connected kit names the project's device.
--url     must be one of the URLs printed by --list-usb (ftdi_program's own format, e.g.
          ftdi://0x0403:0x6011:1:4/1 on Windows); pyftdi's URLs (ftdi://ftdi:4232:...) are rejected.

Combined image: outflow/<name>.hex at 0x0, <app>.bin at --fw-addr (default: read from the bootloader .hex
the SoC embeds, else USER_SOFTWARE_FLASH in bootloaderConfig.h, else 0x380000, 0x500000 on Ti375), one byte per line, gaps 0xFF -> outflow/combined_<app>.hex.

Modes (--mode auto picks from the device):
  active       SPI Active through the board's FTDI SPI port: erase_flash, then active.
               Used for boards with a known erase size (Ti60F225, T120F324, T120F576).
  jtag_bridge  SPI Active using JTAG Bridge (needs only JTAG): load the JTAG-to-SPI flash loader
               from <efinity>/pgm/fli/<family>/ over JTAG, write the image with the bridge, then
               load outflow/<name>.bit over JTAG so the design (and the SoC bootloader) starts
               without a reset. Used for every other device (e.g. Ti180J484, Ti125, Ti120, Ti375), and
               by auto mode when an SPI step fails (for example "Cannot get SPI url").
--loader  full path, or just the file name from <efinity>/pgm/fli/<family>/.
"""
import argparse
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from project import find, fw_glob, jtag_id, own_bootloader, serial_kwargs  # noqa: E402
from run_log import auto  # noqa: E402

WRAP = "flash.cmd" if os.name == "nt" else "flash.sh"

# Minimum erase sizes from the EVSoC README for boards flashed through the FTDI SPI port.
ERASE = {"Ti60F225": 0x800000, "T120F324": 0x1000000, "T120F576": 0x1000000}

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("app")
ap.add_argument("--boot-wait", type=int, default=None, help="longest wait for the boot text in seconds")
ap.add_argument("--fw-addr", type=lambda s: int(s, 0), default=None)
ap.add_argument("--expect", nargs="+", default=None, help="UART text that proves boot (several words allowed, quotes optional)")
ap.add_argument("--no-flash", action="store_true")
ap.add_argument("--mode", choices=["auto", "active", "jtag_bridge"], default="auto")
ap.add_argument("--url", default=None, help="FTDI URL when several boards are connected")
ap.add_argument("--loader", default=None, help="JTAG-to-SPI flash loader .bit (jtag_bridge mode)")
ap.add_argument("--reboot", action="store_true", help="restart the FPGA from flash and capture boot; writes nothing")
ap.add_argument("--any-board", action="store_true", help="skip the check that the kit's USB name matches the project's device")
ap.add_argument("--list-usb", action="store_true", help="list the URLs ftdi_program accepts for --url")
a = ap.parse_args()
if a.expect:
    a.expect = " ".join(a.expect).strip("\"'\\ ")  # escaped quotes from a nested shell are not part of the text

proj = Path(a.project).resolve()
p = find(proj)
app_rel = a.app.replace("\\", "/").strip("/")  # gpioDemo, or gpio/gpioDemo under a category folder (Efinity 2026.1+)
app_name = Path(app_rel).name
boot_rec = proj / "outflow" / f"boot_{app_name}.txt"
if a.reboot and not a.expect and not a.list_usb:
    if boot_rec.is_file():
        rec = boot_rec.read_text(encoding="utf-8").splitlines()
        a.expect = rec[1] if len(rec) > 1 else None
    if not a.expect:
        sys.exit(f"FAIL: --reboot needs --expect TEXT (the app's boot banner); {boot_rec.name} does not exist yet "
                 "(it is written by a flash that passed --expect)")
    print(f"EXPECT {a.expect!r} (from {boot_rec.name})")
dev = p["DEVICE"]
boot_cfg = fw_glob(proj, "software/standalone/bootloader/src/bootloaderConfig.h")
boot_m = re.search(r"USER_SOFTWARE_FLASH\s+(0x[0-9a-fA-F]+)", boot_cfg[0].read_text(errors="replace")) if boot_cfg else None
own_boot = own_bootloader(proj)
if a.fw_addr is not None:
    fw_addr, fw_src = a.fw_addr, "--fw-addr"
elif own_boot:  # a prebuilt bootloader in the bitstream: only its own code tells the address
    boot_hex, found, _ = own_boot
    cfg = int(boot_m.group(1), 16) if boot_m else None
    if cfg not in found and len(found) != 1:
        sys.exit(f"STOP: this SoC embeds its own bootloader ({boot_hex}), and its firmware address is not clear "
                 f"(candidates: {', '.join(map(hex, found)) or 'none'}). Find it in the bootloader's source and pass --fw-addr")
    fw_addr, fw_src = (cfg if cfg in found else found[0]), f"the embedded bootloader {boot_hex}"
elif boot_m:  # the generated bootloader reads the firmware from this flash address
    fw_addr, fw_src = int(boot_m.group(1), 16), "bootloaderConfig.h USER_SOFTWARE_FLASH"
else:
    fw_addr, fw_src = (0x500000 if dev.startswith("Ti375") else 0x380000), "default"
if a.fw_addr is not None and own_boot and own_boot[1] and a.fw_addr not in own_boot[1]:
    print(f"WARN: the embedded bootloader {own_boot[0]} reads {', '.join(map(hex, own_boot[1]))}, not {a.fw_addr:#x}: it will not boot")
elif a.fw_addr is not None and not own_boot and boot_m and a.fw_addr != int(boot_m.group(1), 16):
    print(f"WARN: bootloaderConfig.h says {boot_m.group(1)}, not {a.fw_addr:#x}: it will not boot unless the bitstream holds another bootloader")
# A bootloader that copies 16 MB or more from flash first stays silent for tens of seconds (Ti375 32 MB one).
boot_wait = a.boot_wait or (90 if own_boot and own_boot[2] >= 0x1000000 else 10)
mode = a.mode if a.mode != "auto" else ("active" if dev in ERASE else "jtag_bridge")
efx = Path(os.environ.get("EFINITY_HOME") or os.environ.get("EFINITY_DIR", ""))
pgm = efx / "pgm/bin/efx_pgm/ftdi_program.py"
url = ["--url", a.url] if a.url else []
if (a.list_usb or a.reboot) and not pgm.is_file():
    sys.exit(f"FAIL: {pgm} not found; run through {Path(__file__).parent / WRAP} (it sets up Efinity)")
if a.list_usb:
    r = subprocess.run([sys.executable, str(pgm), "-l"], capture_output=True, text=True)
    print(r.stdout + r.stderr)
    print("Pass one of these URLs to --url (pyftdi's ftdi://ftdi:4232:... form is not accepted).")
    sys.exit(r.returncode)

# --- combine + verify ---------------------------------------------------------
bit_hex = proj / "outflow" / f"{p['NAME']}.hex"
bins = sorted(set(fw_glob(proj, f"software/standalone/{app_rel}/build/{app_name}.bin"))
              | set(fw_glob(proj, f"software/standalone/*/{app_rel}/build/{app_name}.bin")))
if a.reboot:
    pass
elif not bit_hex.exists() or not bins:
    sys.exit(f"FAIL: need {bit_hex.name} and build/{app_name}.bin - run efinity-build first")
if not a.reboot:
    bit = bytes(int(t, 16) for t in bit_hex.read_text().split())
    fw = bins[0].read_bytes()
    if len(bit) > fw_addr:
        sys.exit(f"FAIL: bitstream {len(bit):#x} B overlaps firmware at {fw_addr:#x}")
    img = bit + b"\xff" * (fw_addr - len(bit)) + fw
    out = proj / "outflow" / f"combined_{app_name}.hex"
    out.write_text("\n".join(f"{b:02X}" for b in img) + "\n")
    back = bytes(int(t, 16) for t in out.read_text().split())
    assert back[: len(bit)] == bit and back[fw_addr: fw_addr + len(fw)] == fw
    print(f"COMBINE PASS {dev}: bitstream {len(bit):#x} B @0x0, firmware {len(fw):#x} B @{fw_addr:#x}, "
          f"image ends {len(img):#x} -> {out}")
print(f"MODE {mode}" + (" (auto)" if a.mode == "auto" else "") + f"; firmware address from {fw_src}")
if a.no_flash and not a.reboot:
    sys.exit(0)
if not pgm.is_file():
    sys.exit(f"FAIL: {pgm} not found; run through {Path(__file__).parent / WRAP} (it sets up Efinity)")

# Programmer loads a bitstream for another device over JTAG without an error, so compare the kit's USB name first.
if not a.any_board:
    r = subprocess.run([sys.executable, str(pgm), "-l"], capture_output=True, text=True)
    kits = []  # (USB name, device in that name), for names such as "Titanium Ti60F225 Development Kit"
    for block in re.split(r"(?m)^\s*Usb Target:\s*", r.stdout)[1:]:
        m = re.search(r"\bT[iz]?\d+[A-Z]\d+\b", block.splitlines()[0])
        if m and (not a.url or a.url in block.split()):
            kits.append((block.splitlines()[0].rsplit(",", 1)[0], m.group(0)))
    if kits and not any(d.lower() == dev.lower() for _, d in kits):
        sys.exit(f"FAIL: this project is for {dev}, but the connected board is {', '.join(n for n, _ in kits)}. Connect the right "
                 "board (--any-board skips this check, e.g. for your own board behind another kit's USB cable). Nothing was written")
    if len(kits) > 1 and not a.url:
        sys.exit(f"STOP: several boards are connected ({', '.join(n for n, _ in kits)}). Pass --url for the {dev} one "
                 "(--list-usb prints them). Nothing was written")


last_out = ""


def run(args, what):
    global last_out
    r = subprocess.run([sys.executable, str(pgm), *args, *url], capture_output=True, text=True)
    last_out = r.stdout + r.stderr
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
    return r.returncode == 0


def bridge_mode_name():
    """jtag_bridge from Efinity 2025.1; older releases call the same mode jtag_bridge_new."""
    m = re.search(r"(20\d\d)\.(\d)", str(efx))
    return "jtag_bridge_new" if m and (int(m.group(1)), int(m.group(2))) < (2025, 1) else "jtag_bridge"


def loaders():
    """Candidate flash loaders, best guess first: --loader, then a file named after the device's JTAG ID."""
    d = efx / "pgm" / "fli" / p["FAMILY"].lower()
    if a.loader:  # a full path, or just the file name (with or without .bit) from Efinity's loader folder
        f = next((c for c in (Path(a.loader), d / a.loader, d / f"{a.loader}.bit") if c.is_file()), None)
        if not f:
            stop.set()
            sys.exit(f"FAIL: --loader {a.loader} not found here or in {d}; nothing was written")
        return [f, f]
    files = sorted(d.glob("*.bit")) if d.is_dir() else []
    key = jtag_id(dev)
    hit = [f for f in files if key and key[1:].lower() in f.stem.lower()]
    return hit + hit + [f for f in files if f not in hit]  # a single write can fail once: retry the right loader first


# --- UART listeners (start before the design starts: boot output prints once) --
logs, stop = {}, threading.Event()
uart_ok = True
try:
    import serial
    from serial.tools import list_ports

    busy = []

    def listen(port):
        opened = False
        while not stop.is_set():
            try:
                with serial.Serial(port, 115200, timeout=0.1, **serial_kwargs()) as s:
                    opened = True
                    while not stop.is_set():
                        logs[port] += s.read(4096)
            except Exception:
                if not opened:  # another program holds it
                    logs.pop(port, None)
                    busy.append(port)
                    return
                time.sleep(0.3)  # dropped out: a bitstream load can reset the board's USB chip. Reopen

    for cp in list_ports.comports():
        logs[cp.device] = bytearray()
        threading.Thread(target=listen, args=(cp.device,), daemon=True).start()
except ImportError:
    uart_ok = False
    print("UART SKIPPED: pyserial not available in this Python (pip install pyserial); boot cannot be checked")



def use_jtag():
    """After a failed SPI step in auto mode: go on over JTAG. Safe, because a reboot writes nothing and the bridge
    erases and writes the whole image again."""
    if a.mode != "auto":
        return False
    why = "SPI port cannot be opened" if "Cannot get SPI url" in last_out or "local variable 'spi'" in last_out else "SPI step failed"
    print(f"{why}; switching to JTAG (use --mode jtag_bridge to start there)")
    return True


def finish(code=0):
    """Log the run, then exit: 0 pass, 2 written but boot not checked, anything else a failure."""
    res = {0: "PASS", 2: "UNVERIFIED"}.get(code, "FAIL")
    auto("reboot" if a.reboot else "flash", proj, began, res, f"{a.app}, {mode}" + ("" if a.expect else ", boot not checked"))
    sys.exit(code)


began = time.time()
# --- reboot only (nothing written) --------------------------------------------
if a.reboot:
    time.sleep(0.5)  # listeners open before the FPGA restarts
    if mode == "active":
        rd = proj / "outflow" / "reboot_read.hex"
        ok = run(["-m", "read_flash", "--address", "0x0", "--num_bytes", "256", "-o", str(rd)], "reboot")
        if not ok and use_jtag():
            mode = "jtag_bridge"
        else:
            print("REBOOT " + ("PASS: CRESET_N pulsed by read_flash; FPGA reconfigured from flash" if ok else "FAIL: read_flash"))
    if mode != "active":
        bitfile = proj / "outflow" / f"{p['NAME']}.bit"
        ok = bitfile.is_file() and run([str(bitfile), "-m", "jtag"], "reboot")
        print("REBOOT " + ("PASS: bitstream loaded over JTAG; SoC boots the firmware from flash (not a power-up "
                           "configuration from flash)" if ok else "FAIL: JTAG load of " + bitfile.name))
    if not ok:
        stop.set()
        finish(1)
# --- flash --------------------------------------------------------------------
elif mode == "active":
    if dev not in ERASE:
        stop.set()
        finish(f"STOP: no known SPI Active erase size for {dev}; use --mode jtag_bridge")
    erase = max(ERASE[dev], (len(img) + 0xFFFF) & ~0xFFFF)  # never erase less than the image
    for args in (["-m", "erase_flash", "--address", "0x0", "--num_bytes", hex(erase)], ["-m", "active", str(out)]):
        if not run(args, args[1]):
            if use_jtag():
                mode = "jtag_bridge"
                break
            stop.set()
            finish(f"FAIL: ftdi_program {args[1]}")
        print(f"FLASH {args[1]} PASS ({' '.join(args[1:])})")
if not a.reboot and mode != "active":
    cands = loaders()
    if not cands:
        stop.set()
        finish(f"STOP: no flash loader in {efx / 'pgm' / 'fli' / p['FAMILY'].lower()} (needs Efinity 2023.2+); "
                 "pass --loader <file.bit>")
    done = None
    for c in cands:  # the right loader is first when its JTAG ID is known; otherwise try each in turn
        if run([str(c), "-m", "jtag"], "load loader") and run(
                [str(out), "-m", bridge_mode_name(), "--jtag_bridge_mode", "erase_and_write", "--address", "0x0"],
                "bridge write"):
            done = c
            break
        if "No USB target detected" in last_out:
            stop.set()
            finish("FAIL: No USB target detected. The board is not visible: check power, the USB cable and that no other "
                   "program holds JTAG (flash.cmd --list-usb), then rerun. Nothing was written")
        print(f"loader {c.name}: write failed, trying again or the next loader")
    if not done:
        stop.set()
        finish("FAIL: JTAG bridge write failed with every loader (tried: " + ", ".join(dict.fromkeys(c.name for c in cands))
                 + "); pass --loader <file.bit> or check the JTAG cable")
    print(f"FLASH {bridge_mode_name()} PASS (loader {done.name}, erase_and_write @0x0)")
    bitfile = proj / "outflow" / f"{p['NAME']}.bit"
    if bitfile.is_file() and run([str(bitfile), "-m", "jtag"], "start design"):
        print(f"START PASS: {bitfile.name} loaded over JTAG; the SoC boots firmware from flash")
    else:
        print("START SKIPPED: no .bit to load; press the board's reset (or power-cycle) to boot from flash")

if boot_wait > 10 and a.expect:
    print(f"WAIT up to {boot_wait} s for the boot text", flush=True)
until = time.time() + boot_wait
while time.time() < until:
    time.sleep(0.5)
    if a.expect and any(a.expect.encode() in b for b in logs.values()):
        time.sleep(3)  # the lines right after the banner
        break
stop.set()
time.sleep(0.3)
for port, b in logs.items():  # all of it: the screen shows only the end
    if b.strip():
        full = proj / "outflow" / f"uart_{app_name}_{re.sub(r'[^A-Za-z0-9]', '_', port)}.log"
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(bytes(b))
        print(f"UART LOG {full} ({len(b)} bytes)")
what = "REBOOT" if a.reboot else "FLASH"
busy = sorted(set(busy)) if "busy" in dir() else []
if a.expect and not uart_ok:
    print(f"{what} PASS, BOOT NOT CHECKED: pyserial missing, so no COM port was read (pip install pyserial)")
    finish(2)
if a.expect:
    want = a.expect.encode()
    hits = [port for port, b in logs.items() if want in b]
    # The line can glitch while the FPGA configures and lose the first few bytes of the banner (seen on a Ti60F225 kit).
    if not hits:
        cut = next((n for n in range(1, 5) if len(want) - n >= 10 and any(want[n:] in b for b in logs.values())), 0)
        if cut:
            hits = [port for port, b in logs.items() if want[cut:] in b]
            print(f"NOTE: the first {cut} character(s) of the banner were lost on the serial line; the rest matches")
    for port in hits:
        print(f"UART {port} (boot port):\n" + repr(bytes(logs[port][-1500:]))[2:-1])
    if hits:
        boot_rec.parent.mkdir(parents=True, exist_ok=True)
        boot_rec.write_text(f"{hits[0]}\n{a.expect}\n", encoding="utf-8")
        print(f"{what} PASS, BOOT SEEN on {', '.join(hits)}")
        finish(0)
    if busy:
        print(f"UART BLOCKED: {', '.join(busy)} held by another program (a uart.py capture or terminal); "
              "close it and rerun. Boot NOT verified.")
        finish(2)
    others = {port: bytes(b[-200:]) for port, b in logs.items() if b.strip()}
    for port, b in others.items():
        print(f"UART {port}: other text, not the expected banner: {repr(b)[2:-1]}")
    print(f"{what} PASS, BOOT FAIL: {a.expect!r} not seen on {', '.join(logs) or 'any port'} "
          "- check the board's boot mode, then efinix-boot-debug")
    finish(1)
for port, b in logs.items():
    if b.strip():
        print(f"UART {port} (output, not checked):\n" + repr(bytes(b[-1500:]))[2:-1])
if busy:
    print("UART: could not open " + ", ".join(busy) + " (another program holds it)")
print(f"{what} PASS, BOOT UNVERIFIED (pass --expect \"<boot banner>\" to check it)")
finish(0)
