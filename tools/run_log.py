"""Build/flash run log, step timer and support bundle. Run from the repo root.

  run_log.py start --step NAME                       mark the start of a step (time taken from the clock)
  run_log.py end   --step NAME --result PASS|FAIL [--kind build|flash|sim|other] [--change TEXT] [--note TEXT]
                                                     log the step; duration = now - its start
  run_log.py add   --kind ... --result PASS|FAIL [--change TEXT] [--duration SEC] [--note TEXT]
                                                     log without a timer (--duration only if measured)
  run_log.py show  [--last N]                        rows plus total wall time (first start -> last end)
  run_log.py bundle --out .agent-cache/repro.zip --files <file or glob> [...]

build.cmd / build.sh (FPGA step, map-only too) and flash.cmd / flash.sh log themselves through auto() below, into the
.agent-cache/run-log.csv of the repo that holds the project. Set RUN_LOG=0 to switch that off.

Never type a duration you did not measure: use start/end, or leave --duration empty.
"""
import argparse
import csv
import datetime
import glob
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

LOG = Path(".agent-cache/run-log.csv")
STARTS = Path(".agent-cache/run-steps.json")
COLS = ["time", "kind", "step", "commit", "change", "result", "duration_s", "note"]


def now():
    return datetime.datetime.now().replace(microsecond=0)


def commit(cwd=None):
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True, timeout=5).stdout.strip()
        return r.stdout.strip() + ("+dirty" if dirty else "") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def load_starts():
    try:
        return json.loads(STARTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_row(kind, step, change, result, duration, note, root=Path(".")):
    log = Path(root) / LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if log.exists():  # older logs without the step column are rewritten with it
        with log.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    rows.append(dict(zip(COLS, [now().isoformat(), kind, step, commit(root), change, result, duration, note])))
    with log.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def auto(kind, project, started, result, note=""):
    """One row for a run the toolkit timed itself. Never lets a logging problem disturb the build or flash."""
    if os.environ.get("RUN_LOG") == "0":
        return
    try:
        proj = Path(project).resolve()
        root = next((d for d in (proj, *proj.parents) if (d / ".git").exists()), Path.cwd())
        step = proj.relative_to(root).as_posix() if root in (proj, *proj.parents) else proj.name
        write_row(kind, step, "", result, str(int(time.time() - started)), note, root)
    except Exception as e:  # noqa: BLE001
        print(f"NOTE: run not logged ({type(e).__name__}: {e})")


def member(path):
    """Name inside the bundle: relative to the repo root (or the current folder), never with '..' or a drive."""
    p = Path(path).resolve()
    root = next((d for d in (Path.cwd(), *Path.cwd().parents) if (d / ".git").exists()), Path.cwd())
    if root in p.parents:
        return p.relative_to(root).as_posix()
    return "outside/" + "/".join(x.replace(":", "") for x in p.parts[1:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["start", "end", "add", "show", "bundle"])
    ap.add_argument("--step", default="")
    ap.add_argument("--kind", default="other")
    ap.add_argument("--result")
    ap.add_argument("--change", default="")
    ap.add_argument("--duration", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--last", type=int, default=20)
    ap.add_argument("--out", default=".agent-cache/repro.zip")
    ap.add_argument("--files", nargs="*", default=[])
    a = ap.parse_args()

    if a.cmd == "start":
        if not a.step:
            ap.error("--step is required")
        s = load_starts()
        s[a.step] = now().isoformat()
        s.setdefault("_first", s[a.step])
        STARTS.parent.mkdir(parents=True, exist_ok=True)
        STARTS.write_text(json.dumps(s, indent=1), encoding="utf-8")
        print(f"START {a.step} {s[a.step]}")
    elif a.cmd in ("end", "add"):
        if not a.result:
            ap.error("--result is required")
        dur = a.duration
        if a.cmd == "end":
            if not a.step:
                ap.error("--step is required")
            s = load_starts()
            if a.step not in s:
                sys.exit(f"FAIL: no 'start --step {a.step}' recorded")
            dur = str(int((now() - datetime.datetime.fromisoformat(s.pop(a.step))).total_seconds()))
            s["_last"] = now().isoformat()
            STARTS.write_text(json.dumps(s, indent=1), encoding="utf-8")
        write_row(a.kind, a.step, a.change, a.result, dur, a.note)
        print(f"LOGGED {a.step or a.kind} {a.result}" + (f" {dur} s" if dur else "") + f" -> {LOG}")
    elif a.cmd == "show":
        if not LOG.exists():
            print("no runs logged yet")
            return 0
        rows = list(csv.DictReader(LOG.open(encoding="utf-8")))
        for r in rows[-a.last:]:
            print(" | ".join(r.get(c) or "" for c in COLS))
        s = load_starts()
        if "_first" in s and "_last" in s:
            t = datetime.datetime.fromisoformat(s["_last"]) - datetime.datetime.fromisoformat(s["_first"])
            print(f"WALL {s['_first']} -> {s['_last']} = {int(t.total_seconds()) // 60} min {int(t.total_seconds()) % 60} s")
    else:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        files = sorted({p for pat in a.files for p in glob.glob(pat, recursive=True) if Path(p).is_file()})
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in files:
                z.write(p, member(p))
            if LOG.exists():
                z.write(LOG, member(LOG))
        print(f"BUNDLE {out}: {len(files)} files" + (" + run log" if LOG.exists() else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
