"""Run the Efinity FPGA build and report only what is true. build.cmd / build.sh call it; it also runs alone.

Usage (Efinity python; efx.cmd / efx.sh set it up):
  fpga.py <project-folder>               checks, then efx_run (synthesis -> place and route -> bitstream)
  fpga.py <project-folder> --map-only    checks, then synthesis only: does it fit? (no bitstream)
  fpga.py <project-folder> --check-only  the checks alone, seconds, no Efinity needed

Before the build, when a debug core is switched on: the profile exists, a mark_debug profile is still in outflow/
(Efinity's flow fails if it is moved), and its JTAG User TAP is not one the design already uses.
During the build: stops as soon as the synthesis report needs more block RAM than the device has, instead of
waiting for place and route to fail.
After the build: FAIL on a Python exception, on a FAIL line, or if the timing report or bitstream was not written
by THIS run. An old report left in outflow/ can never look like a pass.
Log: outflow/efx_run.log. Exit 0 pass, 1 fail.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bram import mapped, placed  # noqa: E402
from project import NS, find  # noqa: E402
from run_log import auto  # noqa: E402

# Block RAM totals for the first build, before a place report exists. Only values read from a real report.
BLOCKS = {"Ti60F225": 256}


def debugger(proj, xml):
    """(auto_instantiation on?, profile path as written) from <efx:debugger>."""
    par = {e.get("name"): e.get("value") or "" for e in ET.parse(proj / xml).getroot().findall("efx:debugger/efx:param", NS)}
    return par.get("auto_instantiation", "off").lower() in ("on", "1", "true"), par.get("profile", "")


def taps_in(obj):
    """Every USER1..USER4 named under a jtag / tap key, anywhere in the profile JSON."""
    found = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and re.search(r"jtag|tap", k, re.I):
                found |= set(re.findall(r"USER[1-4]", v.upper()))
            found |= taps_in(v)
    elif isinstance(obj, list):
        for v in obj:
            found |= taps_in(v)
    return found


def used_taps(proj):
    """{USERn: block name} for JTAG blocks that the design's own RTL connects."""
    rtl = "\n".join(f.read_text(errors="replace") for g in ("*.v", "*.sv", "*.vhd", "source/**/*.v", "source/**/*.sv")
                    for f in proj.glob(g) if not f.name.startswith("debug_top"))
    out = {}
    for f in proj.glob("*.peri.xml"):
        for tag in re.findall(r"<efxpt:jtag\s[^>]*>", f.read_text(errors="replace")):
            name, tap = re.search(r'\bname="([^"]+)"', tag), re.search(r'jtag_def="JTAG_(USER\d)"', tag)
            if name and tap and re.search(rf"\b{re.escape(name.group(1))}_\w+", rtl):
                out[tap.group(1)] = name.group(1)
    return out


def preflight(proj, p):
    on, prof = debugger(proj, p["XML"])
    if not on:
        print("DEBUG CORE off (Debug Wizard / mark_debug insertion; a core added by hand in the RTL is still built)")
        return True
    f = proj / prof
    base = Path(prof.replace("\\", "/")).name
    if base == "debug_profile.mark_debug.json" and f.resolve().parent != (proj / "outflow").resolve():
        print(f"CHECK FAIL: profile is '{prof}'. Efinity only accepts outflow/{base}; point the project .xml there")
        return False
    if not f.is_file():
        print(f"CHECK FAIL: debug core is on but {prof} does not exist. mark_debug: build once with the core off; "
              "Efinity writes the file")
        return False
    try:
        taps = taps_in(json.loads(f.read_text(encoding="utf-8-sig")))
    except ValueError as e:
        print(f"CHECK FAIL: {prof} is not valid JSON ({e})")
        return False
    used = used_taps(proj)
    clash = [t for t in sorted(taps) if t in used]
    if clash:
        free = [t for t in ("USER1", "USER2") if t not in used]
        print(f"CHECK FAIL: debug core uses {clash[0]}, already used by {used[clash[0]]}. "
              + (f"Use {free[0]}" if free else "USER1 and USER2 are both taken: add the probes to the existing manual "
                 "profile instead") + " (efinix-debug-profiles)")
        return False
    print(f"DEBUG CORE on: {prof}, TAP {', '.join(sorted(taps)) or 'not found in the profile: check it by eye'}"
          + (f"; design uses {', '.join(f'{t} ({n})' for t, n in used.items())}" if used else ""))
    return True


def stale_core(proj, p):
    """The generated core's path if it does not carry the profile's UUIDs. Efinity can keep a core from an earlier
    build in work_dbg/ when the probe list is the same."""
    on, prof = debugger(proj, p["XML"])
    if not on or not (proj / prof).is_file():
        return None
    want = [c.get("uuid", "").lower() for c in json.loads((proj / prof).read_text(encoding="utf-8-sig")).get("debug_cores", [])]
    tops = [f for f in proj.glob("**/debug_top*.v") if f.is_file()]
    texts = [f.read_text(errors="replace").lower() for f in tops]
    # only judge files that hold UUIDs in the known form (32 hex digits)
    held = [(f, t) for f, t in zip(tops, texts) if re.search(r"\b(?:128'h)?[0-9a-f]{32}\b", t)]
    if not want or not all(want) or not held or any(all(u in t for u in want) for _, t in held):
        return None
    return held[0][0].relative_to(proj).as_posix()


def stop_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGTERM)
    proc.wait()


def main():
    ap = argparse.ArgumentParser(description="Efinity FPGA build with honest results; see the top of this file")
    ap.add_argument("project")
    ap.add_argument("--map-only", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    p = find(proj)
    name, out = p["NAME"], proj / "outflow"
    if not preflight(proj, p):
        return 1
    if a.check_only:
        print("CHECK PASS")
        return 0
    out.mkdir(exist_ok=True)
    use = placed(proj, name)
    total = use[1] if use else BLOCKS.get(p["DEVICE"])
    extra = ["--flow", "map"] if a.map_only else []
    if os.name == "nt":
        cmd = ["cmd", "/c", "efx_run.bat", p["XML"], *extra]
    else:
        cmd = [sys.executable, os.environ.get("EFX_RUN", "efx_run.py"), p["XML"], *extra]
    rpt, log = out / f"{name}.map.rpt", out / "efx_run.log"
    start = time.time() - 2  # file systems round the time
    fresh = lambda f: f.is_file() and f.stat().st_mtime >= start
    seen = too_big = None
    with open(log, "w", encoding="utf-8", errors="replace") as fh:
        proc = subprocess.Popen(cmd, cwd=proj, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                start_new_session=os.name != "nt")
        while proc.poll() is None:
            time.sleep(1)
            # read a new report once it has stopped changing; synthesis can write it twice with a debug core
            if total and fresh(rpt) and rpt.stat().st_mtime != seen and time.time() - rpt.stat().st_mtime > 5:
                seen = rpt.stat().st_mtime
                n = mapped(proj, name)
                if n and n > total:
                    too_big = n
                    stop_tree(proc)
    text = log.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if re.match(r" *[a-z]* :", line):
            print(line)
    err = f"see outflow/efx_run.log and outflow/{name}.err.log"
    n = mapped(proj, name) if fresh(rpt) else None
    if too_big or (n and total and n > total):
        print(f"FAIL: needs {too_big or n} block RAMs, device has {total}. Stopped after synthesis; make a memory or "
              "the debug core smaller (bram.py)")
        return 1
    if "Traceback (most recent call last)" in text:
        last = [ln for ln in text.split("Traceback (most recent call last)")[-1].splitlines() if re.match(r"\w[\w.]*(Error|Exception|Exit)\b", ln)]
        print(f"FAIL: efx_run stopped on a Python exception{': ' + last[0] if last else ''}; {err}")
        return 1
    if "FAIL" in text:
        print(f"FAIL: efx_run, {err}")
        return 1
    if a.map_only:
        if not fresh(rpt):
            print(f"FAIL: synthesis wrote no new {rpt.name}; {err}")
            return 1
        print(f"MAP PASS: {n if n is not None else '?'} of {total or '?'} block RAMs after synthesis"
              + ("" if n and total else " (compare with the device by hand)"))
        return 0
    old = [f.name for f in (out / f"{name}.timing.rpt", out / f"{name}.hex") if not fresh(f)]
    if old:
        print(f"FAIL: {', '.join(old)} not written by this build (missing, or left from an earlier one); {err}")
        return 1
    if proc.returncode:
        print(f"WARN: efx_run returned {proc.returncode} although the outputs are new; {err}")
    if debugger(proj, p["XML"])[0] and not any(proj.glob("**/debug_top*.v")):
        print("WARN: debug core is on but no debug_top.v was found; check that the core is in the resource report")
    old = stale_core(proj, p)
    if old:
        print(f"FAIL: the build reused an old debug core ({old}); its UUID is not the profile's, so the Debugger will refuse "
              "it. Rename the project's work_dbg folder and build again")
        return 1
    print("FPGA PASS")
    return 0


if __name__ == "__main__":
    began = time.time()
    rc = main()
    if "--check-only" not in sys.argv:
        auto("build", sys.argv[1], began, "FAIL" if rc else "PASS", "synthesis only" if "--map-only" in sys.argv else "fpga")
    sys.exit(rc)
