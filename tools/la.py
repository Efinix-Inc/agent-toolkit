"""Logic Analyzer captures and Virtual I/O from a script, without the Debugger window.

Run with Efinity's Python (efx.cmd / efx.sh). PROJECT is the project folder, PROFILE the debug profile .json that
was built into the bitstream on the board (a path from the current folder, or one inside PROJECT such as
dbg_manual.json or outflow/debug_profile.mark_debug.json).
  efx.cmd la.py PROJECT PROFILE info                                cores, signals, state (first check that it connects)
  efx.cmd la.py PROJECT PROFILE now OUT.vcd                         capture at once, no trigger
  efx.cmd la.py PROJECT PROFILE capture OUT.vcd SIG=1 [SIG==5 ..]   arm, wait, save
        [--run "COMMAND"]   after arming, release JTAG and run COMMAND to cause the event (it may use JTAG or UART)
        [--pos N] [--op AND|OR] [--count N] [--timeout S]
  efx.cmd la.py PROJECT PROFILE vio                                 read all Virtual I/O probes
  efx.cmd la.py PROJECT PROFILE press SIG [--times N] [--hold S] [--after S]   press and release a 1-bit source
  python  la.py summary OUT.csv [--max N]                           rows where something changes (any Python 3)

Triggers: 1-bit SIG=0, 1, R (rising), F (falling), B (both); wider SIG==N or SIG!=N, decimal. SIG is the signal
name without its path, or with it when two signals share a name.
capture and now also write OUT.csv, one column per signal. JTAG is always released at the end.
Exit 0 done, 1 failed or never triggered.

This uses Efinity's internal debugger API, which is not documented and can change between versions. The calls come
from scripts that worked on Ti60F225 with Efinity 2026.1. If it fails, use the Debugger window (efinix-debug-capture).
Close the Debugger window first: one program at a time can use JTAG.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

EDGE = {"0": 1, "1": 2, "X": 3, "R": 4, "F": 5, "B": 6}  # 1-bit trigger codes of the debug core


def summary(path, most):
    rows = list(csv.reader(open(path, encoding="utf-8")))
    names, data = rows[0][1:], [[int(x) for x in r] for r in rows[1:]]
    wide = [max(r[i + 1] for r in data) > 1 for i in range(len(names))]
    # a signal that toggles all the time (a valid, a clock enable) would hide the events
    busy = {i for i in range(len(names))
            if sum(p[i + 1] != q[i + 1] and not (wide[i] and q[i + 1] - p[i + 1] == 1) for p, q in zip(data, data[1:])) > len(data) // 10}
    prev, shown = None, 0
    print(f"SAMPLES {len(data)}" + (f"; not listed, they change all the time: {', '.join(names[i] for i in sorted(busy))}" if busy else ""))
    for r in data:
        v = r[1:]
        change = []
        for i, n in enumerate(names):
            if prev is None:
                change.append(f"{n}={v[i]}")
                continue
            d = v[i] - prev[i]
            if d and i not in busy and not (wide[i] and d == 1):  # a counter that simply counts is not news
                change.append(f"{n}={v[i]}")
        if change:
            if shown < most:
                print(f"{r[0]:5d}  " + " ".join(change))
            shown += 1
        prev = v
    if shown > most:
        print(f"... {shown - most} more rows with changes (--max {shown})")
    print("LAST   " + " ".join(f"{n}={x}" for n, x in zip(names, prev)))


class Quiet:
    """The message sink Efinity's classes expect."""

    def write_error_msg(self, m): print("EFINITY ERROR", m)

    def write_warning_msg(self, m): print("EFINITY WARN", m)

    def __getattr__(self, n): return lambda *a, **k: None


class Session:
    """One JTAG + debug session. keep=True leaves an armed or finished capture in the core untouched; opening a
    session normally resets every core, which cancels a waiting trigger."""

    def __init__(self, a, keep):
        home = os.environ.get("EFINITY_HOME") or os.environ.get("EFINITY_DIR")
        if not home:
            sys.exit("FAIL: Efinity environment not set; run through efx.cmd / efx.sh")
        sys.path[:0] = [os.path.join(home, "debugger", "bin"), os.path.join(home, "pgm", "bin")]
        from efx_dbg.engine import DebugEngine
        from efx_dbg.jtag import LogicNController
        from efx_pgm.define import JtagParameters
        from efx_pgm.efx_hw_manager import EfxHwManager
        from fpga import taps_in
        from project import find, jtag_id
        if keep:
            LogicNController.soft_reset = lambda self, je: None
            DebugEngine.global_soft_reset = lambda self: None
        dev = find(a.project)["DEVICE"]
        code = a.idcode or jtag_id(dev)
        taps = taps_in(json.loads(Path(a.profile).read_text(encoding="utf-8-sig")))
        tap = a.tap or (taps.pop() if len(taps) == 1 else None)
        if not code or not tap:
            sys.exit(f"FAIL: {'JTAG ID of ' + dev if not code else 'User TAP'} not known; pass "
                     + ("--idcode" if not code else "--tap USER1|USER2"))
        self.mgr, self.js, self.ds = EfxHwManager(Quiet()), None, None
        profile = self.mgr.parse_debug_profile(str(a.profile))
        urls = [] if a.url else self.mgr.get_default_jtag_url(self.mgr.get_usb_connections())
        if not a.url and not urls:
            sys.exit("FAIL: no board found on USB: check the cable and driver (efinix-board, efinity-install)")
        url = a.url or urls[0]
        par = JtagParameters(frequency=6e6, url=url, target_num=1, jtag_user=tap, plain_jtag=False,
                             jtag_backend=os.environ.get("JTAG_BACKEND", "pyftdi"),
                             devices=[{"chip_num": 1, "id_code": "0x" + code, "ir_width": 5, "istr_code": None}])
        self.where = f"{dev} {tap} {url}"
        try:
            self.js = self.mgr.create_jtag_session(par)
            self.ds = self.mgr.create_debug_session(self.js, profile)
            self.dbg = self.mgr._sessions.dbg.get(self.ds)
        except BaseException:
            self.close()
            raise

    def spec(self, core):
        return self.dbg.debug_profile.get_core_spec(core)

    def close(self):
        if self.ds is not None:
            self.mgr.close_debug_session(self.ds)
        if self.js is not None:
            self.mgr.close_jtag_session(self.js)
        self.ds = self.js = None


def short(names):
    """Signal names without their path, unless that makes two of them equal."""
    s = [n.split("/")[-1] for n in names]
    return [x if s.count(x) == 1 else n for x, n in zip(s, names)]


def core_of(profile, kind, want):
    cores = [c for c in json.loads(Path(profile).read_text(encoding="utf-8-sig")).get("debug_cores", []) if c.get("type") == kind]
    pick = next((c for c in cores if want in (None, c["name"])), None)
    if not pick:
        sys.exit(f"FAIL: no {'Logic Analyzer' if kind == 'la' else 'Virtual I/O'} core{' ' + want if want else ''} in {profile}")
    return pick


def arm(a, s, core, immediate):
    from efx_dbg.define import LogicNCaptureMode
    spec = s.spec(core)
    raw = spec.get_probes()  # (name, width, type, id)
    ids = {}
    for sh, (n, w, _, pid) in zip(short([p[0] for p in raw]), raw):
        ids[sh] = ids[n] = (pid, w)
    rules = {}
    for t in a.trig:
        op = next((o for o in ("==", "!=", "=") if o in t), None)
        name, val = t.split(op, 1) if op else (t, "")
        if name not in ids:
            sys.exit(f"FAIL: no trigger signal '{name}'. Available: {', '.join(short([p[0] for p in raw]))}")
        pid, w = ids[name]
        if w == 1 and op != "!=" and val.upper() in EDGE:
            rules[pid] = {"pttrn": EDGE[val.upper()], "value": "0", "radix": 2}
        elif w > 1 and val.isdigit():
            rules[pid] = {"pttrn": 2 if op == "!=" else 1, "value": val, "radix": 10}
        else:
            sys.exit(f"FAIL: trigger '{t}': {name} has {w} bit(s); use " + ("SIG=0|1|R|F|B" if w == 1 else "SIG==N or SIG!=N"))
    depth = spec.get_depth()
    pos = depth // 2 if a.pos is None else a.pos
    if not 0 <= pos < depth:
        sys.exit(f"FAIL: --pos must be 0 to {depth - 1}")
    probes = [{"pid": pid, "trigger_setting": rules[pid]} if pid in rules else {"pid": pid}
              for pid in sorted({p[3] for p in raw})]
    s.mgr.la_run(s.ds, core, {"probes": probes, "capture_mode": LogicNCaptureMode.ALWAYS, "trig_pos": pos,
                              "tu_pttrn": a.op, "cu_pttrn": "AND", "num_window": 1, "window_depth": depth,
                              "skip_count": a.count}, immediate)
    time.sleep(0.2)
    print(f"ARMED {core} {' '.join(a.trig) or 'immediate'}, trigger at sample {pos} of {depth}: "
          f"{s.mgr.la_get_status(s.ds, core)['state']}", flush=True)


def read(a, s, core):
    end = time.time() + a.timeout
    st = s.mgr.la_get_status(s.ds, core)["state"]
    while st != "FULL" and time.time() < end:
        time.sleep(0.3)
        st = s.mgr.la_get_status(s.ds, core)["state"]
    if st != "FULL":
        print(f"FAIL: not triggered in {a.timeout:g} s (state {st}). Use 'now' to see the real values")
        return 1
    spec, ctl = s.spec(core), s.dbg.get_controller_by_name(core)
    depth = spec.get_depth()
    ctl.set_property("window_depth", depth)
    ctl.set_property("num_window", 1)
    buf = ctl.read()
    out = Path(a.out).with_suffix(".vcd")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        ctl.export_vcd(f, buf, depth)
    raw = spec.get_probes(trig_en=False)
    with open(out.with_suffix(".csv"), "w", encoding="utf-8") as f:
        f.write("sample," + ",".join(short([p[0] for p in raw])) + "\n")
        for i, word in enumerate(buf):
            bits, vals = repr(word), []
            hi = len(bits)
            for _, w, *_ in raw:  # the first signal is in the lowest bits
                vals.append(str(int(bits[hi - w:hi], 2)))
                hi -= w
            f.write(f"{i}," + ",".join(vals) + "\n")
    print(f"CAPTURE PASS: {len(buf)} samples -> {out} and .csv")
    return 0


def vio_line(s, core, tag):
    names = short([n for n, _ in s.spec(core).get_probe_ins()])
    vals = {n: int(b) for n, b in zip(names, s.mgr.vio_read(s.ds, core))}
    print(f"{time.strftime('%H:%M:%S')} {tag:7s} " + " ".join(f"{k}={v}" for k, v in vals.items()), flush=True)


def press(a, s, core):
    from pyftdi.bits import BitSequence
    # sources are the entries with an initial value; a write sets all of them, in profile order
    src = [p for p in core["probes"] if p.get("init") is not None]
    init = [int(str(p["init"]), 0) for p in src]
    i = next((k for k, p in enumerate(src) if p["name"] == a.signal), None)
    if i is None or src[i]["width"] != 1:
        sys.exit(f"FAIL: '{a.signal}' is not a 1-bit source. Sources: {', '.join(p['name'] for p in src) or 'none'}")

    def write(vals):
        s.mgr.vio_write(s.ds, core["name"], [BitSequence(v, length=p["width"]) for v, p in zip(vals, src)])

    held = [1 - v if k == i else v for k, v in enumerate(init)]
    if len(src) > 1:
        print("NOTE: the other sources are set to their initial values")
    for n in range(a.times):
        vio_line(s, core["name"], "before")
        try:
            write(held)
            time.sleep(a.hold)
            vio_line(s, core["name"], "held")
        finally:
            write(init)
        for _ in range(max(1, round(a.after))):
            time.sleep(min(1, a.after))
            vio_line(s, core["name"], "after")
        print(f"PRESS {n + 1} of {a.times} done")
    print("Compare the 'after' lines: a frame or heartbeat counter must move again. If the values freeze after the first "
          "press, the reset also stopped the core's clock")


def main():
    if sys.argv[1:2] == ["summary"]:
        ap = argparse.ArgumentParser(prog="la.py summary")
        ap.add_argument("csv")
        ap.add_argument("--max", type=int, default=60)
        a = ap.parse_args(sys.argv[2:])
        return summary(a.csv, a.max)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("profile", type=Path)
    opt = argparse.ArgumentParser(add_help=False)
    opt.add_argument("--core", help="core name when the profile has several of one kind")
    opt.add_argument("--tap")
    opt.add_argument("--url", help="board to use when several are connected (flash.cmd --list-usb)")
    opt.add_argument("--idcode", help="8 hex digits, only for a device that the toolkit does not know")
    opt.add_argument("--timeout", type=float, default=20)
    trg = argparse.ArgumentParser(add_help=False)
    trg.add_argument("--pos", type=int)
    trg.add_argument("--op", choices=["AND", "OR"], default="AND")
    trg.add_argument("--count", type=int, default=1, help="trigger on the Nth match")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", parents=[opt])
    c = sub.add_parser("now", parents=[opt])
    c.add_argument("out")
    c = sub.add_parser("capture", parents=[opt, trg])
    c.add_argument("out")
    c.add_argument("trig", nargs="+")
    c.add_argument("--run")
    c = sub.add_parser("_arm", parents=[opt, trg])
    c.add_argument("trig", nargs="+")
    c = sub.add_parser("_read", parents=[opt])
    c.add_argument("out")
    sub.add_parser("vio", parents=[opt])
    c = sub.add_parser("press", parents=[opt])
    c.add_argument("signal")
    c.add_argument("--times", type=int, default=1)
    c.add_argument("--hold", type=float, default=0.5)
    c.add_argument("--after", type=float, default=5)
    a = ap.parse_args()
    if not a.profile.is_file() and not a.profile.is_absolute() and (Path(a.project) / a.profile).is_file():
        a.profile = Path(a.project) / a.profile  # a bare name such as dbg_manual.json means the project folder's file
    if not a.profile.is_file():
        sys.exit(f"FAIL: no profile {a.profile} (looked in the current folder and in {a.project})")
    a.profile = a.profile.resolve()

    if a.cmd == "capture" and a.run:  # arm, let go of JTAG, cause the event, then reconnect without a reset
        me = [sys.executable, __file__, a.project, str(a.profile)]
        same = [x for k in ("core", "tap", "url", "idcode") if getattr(a, k) for x in (f"--{k}", getattr(a, k))]
        pos = ["--pos", str(a.pos)] if a.pos is not None else []
        if subprocess.run([*me, "_arm", *a.trig, *pos, "--op", a.op, "--count", str(a.count), *same]).returncode:
            return 1
        r = subprocess.run(a.run, shell=True)
        print(f"RUN exit {r.returncode}: {a.run}", flush=True)
        return subprocess.run([*me, "_read", a.out, "--timeout", str(a.timeout), *same]).returncode

    core = core_of(a.profile, "vio" if a.cmd in ("vio", "press") else "la", a.core) if a.cmd != "info" else None
    if a.cmd == "now":
        a.trig, a.pos, a.op, a.count = [], None, "AND", 1
    s = None
    try:
        s = Session(a, keep=a.cmd in ("_read", "vio", "press", "info"))
        if a.cmd == "info":
            print("CONNECTED", s.where)
            for c in json.loads(a.profile.read_text(encoding="utf-8-sig"))["debug_cores"]:
                sig = ", ".join(f"{n}[{p['width']}]" for n, p in zip(short([p["name"] for p in c["probes"]]), c["probes"]))
                state = f", state {s.mgr.la_get_status(s.ds, c['name'])['state']}, depth {c['data_depth']}" if c["type"] == "la" else ""
                print(f"{c['name']} ({c['type']}{state}): {sig}")
        elif a.cmd in ("now", "capture", "_arm"):
            arm(a, s, core["name"], a.cmd == "now")
        if a.cmd in ("now", "capture", "_read"):
            return read(a, s, core["name"])
        if a.cmd == "vio":
            vio_line(s, core["name"], "now")
        if a.cmd == "press":
            press(a, s, core)
        return 0
    except Exception as e:  # Efinity raises its own types; keep the message, never leave JTAG open
        print(f"FAIL: {type(e).__name__}: {e}")
        if "uuid" in str(e).lower():
            print("The core on the board is not from this profile: wrong bitstream or profile, or the build reused an old "
                  "core (efinix-debug-capture, Problems)")
        return 1
    finally:
        if s:
            s.close()


if __name__ == "__main__":
    sys.exit(main())
