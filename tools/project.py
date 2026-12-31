"""Find the Efinity project in a folder. Usage: python project.py <folder>  -> prints NAME/FAMILY/DEVICE/SOC lines.

Works for any Efinity project: the project file is the one *.xml whose root is efx:project
(e.g. edge_vision_soc.xml in EVSoC, tinyml_soc.xml in TinyML). SOC is the Sapphire IP folder
under ip/ (SapphireSoc, or EfxSapphireHpSoc_slb on Ti375).
"""
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"efx": "http://www.efinixinc.com/enf_proj"}
# Titanium / Topaz JTAG device IDs (from <efinity>/pgm/bin/device_db.xml), used to pick the flash loader
# <efinity>/pgm/fli/<family>/u<IDCODE>.bit. Longest matching device-name prefix wins.
IDCODE = {"Ti35": "10661A79", "Ti40": "00642A79", "Ti60": "10660A79", "Ti70": "00640A79",
          "Ti85": "006C2A79", "TJ85": "006C2EF3",
          "Ti90": "00691A79", "Ti90L484": "00688A79", "Ti95": "006E2A79",
          "Ti120": "00692A79", "Ti120L484": "0068CA79", "Ti125": "006E0A79",
          "Ti135": "006C0A79", "TJ135": "006C0EF3", "Ti165": "006A1A79", "TJ165": "006A1EF3",
          "Ti180M": "00680A79", "Ti180J": "00690A79", "Ti180L484": "00684A79",
          "Ti240": "006A2A79", "TJ240": "006A2EF3", "Ti375": "006A0A79", "TJ375": "006A0EF3",
          "Tz50": "10668A79", "TP50": "10678A79", "Tz75": "006C8A79", "TP75": "006D8EF3",
          "Tz100": "006C9A79", "TP100": "006D9EF3", "Tz110": "00698A79", "TP110": "0069CA79",
          "Tz170": "00699A79", "TP170": "0069DA79", "Tz200": "006A8A79", "TP200": "006B8EF3",
          "Tz325": "006A9A79", "TP325": "006B9EF3"}


# on-chip RAM bytes -> (region, stack, heap) in KB, from efx_soc 4.0.0's ip_migration_handling.py
LD_KB = [(4096, (4, 2, 2)), (8192, (8, 4, 4)), (16384, (16, 8, 8)), (32768, (32, 16, 16)), (65536, (64, 32, 32)),
         (131072, (124, 64, 64)), (262144, (252, 128, 128)), (524288, (508, 256, 256))]


def jtag_id(device):
    """8-digit JTAG ID of a Titanium / Topaz device name such as Ti60F225, or None."""
    return next((v for k, v in sorted(IDCODE.items(), key=lambda kv: -len(kv[0])) if device.startswith(k)
                 and ("L484" in k) == ("L484" in device)), None)


def find(folder):
    folder = Path(folder).resolve()
    for x in sorted(folder.glob("*.xml")):
        if x.name.endswith(".peri.xml"):
            continue
        root = ET.parse(x).getroot()
        if root.tag == "{%s}project" % NS["efx"]:
            info = root.find("efx:device_info", NS)
            socs = sorted(p.parent.name for p in folder.glob("ip/*Sapphire*/settings.json"))
            return {"NAME": root.get("name"), "XML": x.name,
                    "FAMILY": info.find("efx:family", NS).get("name"),
                    "DEVICE": info.find("efx:device", NS).get("name"),
                    "SOC": socs[0] if socs else ""}
    sys.exit(f"FAIL: no Efinity project .xml in {folder}")


def fw_glob(folder, pattern):
    """Sorted matches of <folder>/embedded_sw/*/<pattern>, without the <soc>_bak folders that an SoC upgrade
    leaves behind (Efinity 2026.2+): they hold the previous BSP and old binaries."""
    return sorted(m for m in Path(folder).glob(f"embedded_sw/*/{pattern}")
                  if not m.relative_to(folder).parts[1].endswith("_bak"))


def long_path(p):
    """Absolute path that Windows accepts beyond 260 characters; unchanged elsewhere."""
    p = os.path.abspath(p)
    return Path(p if os.name != "nt" or p.startswith("\\\\") else "\\\\?\\" + p)


def _skip_build(folder, names):
    """Skip compiled output, but not TensorFlow's BUILD files (Windows ignores case, so a name pattern hits both)."""
    return [n for n in names if n == "build" and (Path(folder) / n).is_dir()]


def restore_apps(folder, soc):
    """After an SoC upgrade, copy back from embedded_sw/<soc>_bak what the project added to the old firmware folder:
    app folders (with a makefile), and files such as common/tinyml_lib.a next to the BSP's own. Only what is missing
    from the new embedded_sw/<soc> is copied; nothing in it is overwritten. Returns the restored names."""
    new, old = (long_path(Path(folder) / "embedded_sw" / n / "software") for n in (soc, f"{soc}_bak"))
    done = []
    for kind in ("standalone", "freeRTOS"):
        apps = {mk.parent for pat in ("*/makefile", "*/*/makefile") for mk in (old / kind).glob(pat)}
        for d in sorted(apps):
            app = d.relative_to(old)
            # an Efinix example that only moved to another category folder is not the user's app
            if (new / app).exists() or (new / kind / d.name / "makefile").is_file() \
                    or any((new / kind).glob(f"*/{d.name}/makefile")):
                continue
            shutil.copytree(d, new / app, ignore=_skip_build)
            done.append(app.as_posix())
        for f in sorted((old / kind).rglob("*")):
            rel = f.relative_to(old)
            if f.is_file() and not apps & set(f.parents) and not (new / rel).exists():
                (new / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, new / rel)
                done.append(rel.as_posix())
    return done


def own_bootloader(folder):
    """(file name, [flash addresses it can read from], copy size) when the SoC embeds its own bootloader .hex (APP_OVERWRITE on the
    hard SoC, HexFile_PathEnable on the soft one); the generated bootloaderConfig.h is then not used. None otherwise.
    The addresses are the constants of 1 MB to 16 MB loaded by the code; 16 MB to 64 MB is the size it copies to memory
    before main(), which delays the first UART text (0 if there is none)."""
    for sj in sorted(Path(folder).glob("ip/*/settings.json")):
        try:
            conf = json.loads(sj.read_text(encoding="utf-8")).get("conf", {})
        except (OSError, ValueError):
            continue
        for on, path in (("APP_OVERWRITE", "APP_OVERWRITE_PATH"), ("HexFile_PathEnable", "HexFile_Path")):
            f = str(conf.get(path, "")).strip("\"' ")
            if not f or not _on(conf.get(on, "0")):
                continue
            hexf = Path(f) if Path(f).is_absolute() else Path(folder) / f
            if not hexf.is_file():
                return hexf.name, [], 0
            mem, base = {}, 0
            for line in hexf.read_text(errors="replace").split():
                if not re.fullmatch(r":(?:[0-9A-Fa-f]{2})+", line):
                    continue
                b = bytes.fromhex(line[1:])
                if b[3] == 0:
                    mem.update({base + (b[1] << 8 | b[2]) + i: x for i, x in enumerate(b[4:4 + b[0]])})
                elif b[3] in (2, 4):
                    base = int.from_bytes(b[4:6], "big") << (4 if b[3] == 2 else 16)
            found = set()
            for a in mem:
                if a % 2 == 0 and all(a + i in mem for i in range(4)):
                    w = int.from_bytes(bytes(mem[a + i] for i in range(4)), "little")
                    if w & 0x7F == 0x37 and 0x100000 <= w & 0xFFFFF000 <= 0x4000000:  # RISC-V lui
                        found.add(w & 0xFFFFF000)
            return hexf.name, sorted(x for x in found if x < 0x1000000), max((x for x in found if x >= 0x1000000), default=0)
    return None


def ide_dirs():
    """RISC-V IDE installs, best first: $RISCV_IDE, then the newest under the usual Windows and Linux folders."""
    out = [Path(os.environ["RISCV_IDE"])] if os.environ.get("RISCV_IDE") else []
    home = Path.home()
    for base in (Path("C:/Efinity"), home / "efinity", Path("/opt/efinity"), Path("/usr/local/efinity"),
                 home / "Efinity", home):
        if base.is_dir():
            out += sorted(base.glob("efinity-riscv-ide-*"), reverse=True)
    return [d for d in out if d.is_dir()]


def serial_kwargs():
    """pyserial options so a port held by another program fails to open on Linux too (Windows already refuses)."""
    return {"exclusive": True} if os.name == "posix" else {}


def _on(v):
    v = str(v).strip().strip('"')
    return v.endswith("'b1") or v == "1"


GPIO_WIDTHS = (1, 2, 4, 8, 16, 32)


def set_conf(conf, sets):
    """Apply KEY=VALUE strings to a settings.json conf dict in the file's own number format
    (1'b0, 32'd..., 32'h...). Returns 'SET k: old -> new' lines; exits on an unknown key."""
    msgs = []
    for kv in sets:
        k, _, v = kv.partition("=")
        if k not in conf:
            sys.exit(f"FAIL: --set {k}: not a parameter of this SoC (see conf in settings.json)")
        if re.fullmatch(r"GPIO\dWidth", k) and v not in map(str, GPIO_WIDTHS):  # the IP Manager only says GENERIC_ERROR
            up = next((w for w in GPIO_WIDTHS if v.isdigit() and w >= int(v)), None)
            sys.exit(f"FAIL: --set {kv}: the SoC accepts only {', '.join(map(str, GPIO_WIDTHS))}"
                     + (f"; use {k}={up} and leave the spare bits unconnected" if up else ""))
        old = conf[k]
        m = re.fullmatch(r"(\d+)'([bdh])(\w+)", old)
        if m and not re.fullmatch(r"\d+'[bdh]\w+", v):
            v = f"{m.group(1)}'{m.group(2)}{int(v, 0):{'x' if m.group(2) == 'h' else 'd'}}" if m.group(2) != "b" \
                else f"{m.group(1)}'b{int(v, 0):b}"
        conf[k] = v
        msgs.append(f"SET {k}: {old} -> {v}")
    # From efx_soc 4.0.0 (Efinity 2026.2) the linker sizes also apply to on-chip RAM. Efinix's own upgrade picks them
    # from this table; a later change to on-chip RAM would keep the external-memory sizes and not link or boot.
    keys = {kv.partition("=")[0] for kv in sets}
    if keys & {"DDR", "OCRSize"} and "RV32_MODEL" in conf and not _on(conf.get("DDR", "1'b1")):
        m = re.search(r"(\d+)$", str(conf.get("OCRSize", "")))
        fit = [v for limit, v in LD_KB if m and int(m.group(1)) >= limit]
        for k, v in zip(("LDSize", "LDStackSize", "LDHeapSize"), fit[-1] if fit else ()):
            for name in (k, f"FreeRTOS_{k}"):
                if name in conf and name not in keys and conf[name] != str(v):
                    msgs.append(f"SET {name}: {conf[name]} -> {v} (fits the on-chip RAM)")
                    conf[name] = str(v)
    return msgs


def write_settings(sj, cfg, raw):
    """Write settings.json back with the original line endings."""
    nl = "\r\n" if "\r\n" in raw else "\n"
    Path(sj).write_text(json.dumps(cfg, indent=4).replace("\n", nl) + nl, encoding="utf-8", newline="")


def irq_conflicts(conf):
    """Interrupt IDs used by more than one ENABLED SoC block (the IP Manager rejects these with an unclear
    [CONCAT_VALIDATE_PARAMS] error). Returns (lines describing each clash, suggested --set fixes)."""
    users = {}
    for k, v in conf.items():
        m = re.fullmatch(r"(USER_\d+)_INTR_ID", k)
        en = f"{m.group(1)}_INTR" if m else (re.fullmatch(r"(\w+?)_INT_ID\d*", k) or [None, None])[1]
        if not en or not _on(conf.get(en, "0")):
            continue
        try:
            users.setdefault(int(str(v).strip('"'), 0), []).append(k)
        except ValueError:
            continue
    every = set()
    for k, v in conf.items():  # avoid IDs of disabled blocks too, so enabling them later does not clash
        if re.fullmatch(r"\w+_INTR?_ID\d*", k):
            try:
                every.add(int(str(v).strip('"'), 0))
            except ValueError:
                pass
    lines, fixes, taken = [], [], set(users) | every
    for irq, keys in sorted(users.items()):
        if len(keys) < 2:
            continue
        lines.append(f"interrupt {irq} used by {', '.join(keys)}")
        # keep user interrupts (USER_n_INTR_ID: the RTL drives them) and move SoC peripherals instead
        keys = sorted(keys, key=lambda k: not k.startswith("USER_"))
        for k in keys[1:]:
            new = next(i for i in range(1, 64) if i not in taken)
            taken.add(new)
            fixes.append(f"{k}={new}")
    return lines, fixes


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    for k, v in find(sys.argv[1]).items():
        print(f"{k}={v}")
