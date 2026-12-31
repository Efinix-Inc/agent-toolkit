"""Keep one good build and reuse it, instead of rebuilding a baseline for every task. Needs any Python 3.

  python baseline.py <project-folder> save      after a good build: keep its reports, bitstream and flash images
  python baseline.py <project-folder> check     before a change: is the saved build still valid for these sources?
  python baseline.py <project-folder> compare   after a change: resources and slack, saved build against this one
  --dir PATH                                    a baseline saved elsewhere, e.g. in another clone

check prints BASELINE REUSE (exit 0), or BASELINE STALE with the files that differ, or BASELINE NONE (exit 1). It
compares the FPGA inputs: RTL, constraints, interface, IP settings, memory files and the Efinity version. Firmware
is not compared. Run save BEFORE changing anything, because it records the sources as they are now.
Default place: .agent-cache/baseline/<project-folder-name>/ in the repo.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from project import find  # noqa: E402

KINDS = {".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl", ".f", ".sdc", ".isf", ".mem", ".hex", ".mif", ".bin", ".dat"}
SKIP = {"outflow", "embedded_sw", "ipm", "sim", "Testbench", "testbench"}


def repo(proj):
    return next((d for d in (proj, *proj.parents) if (d / ".git").exists()), proj)


def efinity():
    """The version env.cmd / env.sh would use."""
    d = os.environ.get("EFINITY_DIR") or os.environ.get("EFINITY_HOME")
    if d:
        return Path(d).name
    for base in (Path("C:/Efinity"), Path.home() / "efinity", Path("/opt/efinity"), Path("/usr/local/efinity")):
        v = sorted(x.name for x in base.glob("20*")) if base.is_dir() else []
        if v:
            return v[-1]
    return "unknown"


def canon(e):
    """XML content without formatting, because Efinity rewrites the layout on every build."""
    return [e.tag, sorted(e.attrib.items()), (e.text or "").strip(), [canon(c) for c in e]]


def inputs(proj, p):
    files = {}
    for f in sorted(proj.rglob("*")):
        rel = f.relative_to(proj)
        if not f.is_file() or any(x in SKIP or x.startswith(("work_", "run_AOE", "run_sweep")) for x in rel.parts[:-1]):
            continue
        soc = len(rel.parts) > 2 and rel.parts[0] == "ip" and "Sapphire" in rel.parts[1]  # generated from settings.json
        if f.name == "settings.json" or (f.suffix.lower() in KINDS and not soc and not f.name.startswith("debug_top")
                                         and "_tmpl." not in f.name):
            files[rel.as_posix()] = hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        elif f.name == p["XML"] or f.name.endswith(".peri.xml"):
            root = ET.parse(f).getroot()  # the root's own attributes hold run dates and states
            files[rel.as_posix()] = hashlib.sha256(json.dumps([canon(c) for c in root]).encode()).hexdigest()
    return files


def numbers(folder, name):
    """{'XLRs': (used, total), ...}, {clock: [setup, hold]} from the place and timing reports."""
    res, clk = {}, {}
    f = folder / f"{name}.place.rpt"
    if f.is_file():
        sec = f.read_text(errors="replace").split("Resource Summary (begin)", 1)[-1].split("Resource Summary (end)", 1)[0]
        for k in ("XLRs", "Memory Blocks", "DSP Blocks", "Global Clocks (GBUF)"):
            m = re.search(rf"^\s*{re.escape(k)}:\s*(\d+)\s*/\s*(\d+)", sec, re.M)
            if m:
                res[k] = (int(m.group(1)), int(m.group(2)))
    f = folder / f"{name}.timing.rpt"
    if f.is_file():
        text = f.read_text(errors="replace")
        for i, kind in enumerate(("Setup (Max)", "Hold (Min)")):
            sec = text.split(kind + " Clock Relationship", 1)
            for m in re.finditer(r"^\s*\S+\s+(\S+)\s+-?\d+\.\d+\s+(-?\d+\.\d+)\s+\(\w-\w\)\s*$",
                                 sec[1].split("\n\n", 1)[0] if len(sec) > 1 else "", re.M):
                c = clk.setdefault(m.group(1), [None, None])
                c[i] = min(float(m.group(2)), c[i]) if c[i] is not None else float(m.group(2))
    return res, clk


def key(proj):
    """Folder name; for a test copy under .agent-cache its path there, so no two copies share a baseline."""
    at = next((i for i, x in enumerate(proj.parts) if x.startswith(".agent-cache")), None)
    return proj.name if at is None else "copy-" + "-".join(proj.parts[at + 1:])


def main():
    ap = argparse.ArgumentParser(description="Reusable baseline build; see the top of this file")
    ap.add_argument("project")
    ap.add_argument("cmd", choices=["save", "check", "compare"])
    ap.add_argument("--dir")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    p = find(proj)
    name, out = p["NAME"], proj / "outflow"
    store = Path(a.dir).resolve() if a.dir else repo(proj) / ".agent-cache" / "baseline" / key(proj)
    here = os.path.relpath(proj, repo(proj)).replace(os.sep, "/")
    try:  # the folder name can be taken by another project of the same name in this repo
        if not a.dir and json.loads((store / "baseline.json").read_text(encoding="utf-8")).get("project", here) != here:
            store = store.with_name(here.replace("/", "-"))
    except (OSError, ValueError):
        pass
    rec = store / "baseline.json"
    now = {"efinity": efinity(), "project": here, "files": inputs(proj, p)}

    if a.cmd == "save":
        need = [out / f"{name}{s}" for s in (".timing.rpt", ".place.rpt", ".hex")]
        miss = [f.name for f in need if not f.is_file()]
        if miss:
            print(f"BASELINE FAIL: no {', '.join(miss)} in outflow; build first")
            return 1
        built = min(f.stat().st_mtime for f in need)
        late = [f for f in now["files"] if (proj / f).stat().st_mtime > built and not f.endswith(".xml")]
        if late:
            print(f"BASELINE FAIL: changed after the build: {', '.join(late[:5])}. This build does not match the sources")
            return 1
        store.mkdir(parents=True, exist_ok=True)
        keep = need + [f for f in (out / f"{name}.map.rpt", out / f"{name}.bit") if f.is_file()] + sorted(out.glob("combined_*.hex"))
        for f in keep:
            shutil.copy2(f, store / f.name)
        rec.write_text(json.dumps(now, indent=1), encoding="utf-8")
        print(f"BASELINE SAVED: {len(keep)} files, {len(now['files'])} inputs recorded, Efinity {now['efinity']} -> {store}")
        return 0

    if not rec.is_file():
        print(f"BASELINE NONE: nothing saved in {store}")
        return 1
    old = json.loads(rec.read_text(encoding="utf-8"))
    if a.cmd == "check":
        diff = sorted(f for f in {*old["files"], *now["files"]} if old["files"].get(f) != now["files"].get(f))
        if old["efinity"] != now["efinity"]:
            diff.insert(0, f"Efinity {old['efinity']} -> {now['efinity']}")
        if diff:
            print(f"BASELINE STALE: {len(diff)} differ: " + ", ".join(diff[:8]) + (" ..." if len(diff) > 8 else ""))
            return 1
        print(f"BASELINE REUSE: same sources and Efinity {now['efinity']}. No baseline build needed; files in {store}")
        return 0

    (r0, c0), (r1, c1) = numbers(store, name), numbers(out, name)
    if not r1 or not c1:
        print("COMPARE FAIL: no place or timing report in outflow; build first")
        return 1
    print(f"{'':<24}{'baseline':>18}{'now':>18}")
    for k in r1:
        b = r0.get(k)
        print(f"{k:<24}{f'{b[0]}/{b[1]}' if b else '-':>18}{f'{r1[k][0]}/{r1[k][1]}':>18}" + (f"  {r1[k][0] - b[0]:+d}" if b else ""))
    show = lambda c: " / ".join(f"{v:+.3f}" if v is not None else "-" for v in c) if c else "-"
    print("setup / hold slack, ns")
    for k in sorted({*c0, *c1}, key=lambda k: (c1.get(k) or [99])[0] or 0):
        print(f"{k:<24}{show(c0.get(k)):>18}{show(c1.get(k)):>18}")
    bad = [k for k, v in c1.items() if any(x is not None and x < 0 for x in v)]
    print("COMPARE " + (f"FAIL: negative slack on {', '.join(bad)}" if bad else "PASS: no negative slack"))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
