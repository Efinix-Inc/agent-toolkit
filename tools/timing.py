"""Summarise outflow/<name>.timing.rpt: worst setup/hold slack, FAIL if any is negative.

Usage: python timing.py <project-folder> [project-name]     (the name is read from the project .xml if left out)
"""
import re
import sys
from pathlib import Path

if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
    print(__doc__)
    sys.exit(0 if len(sys.argv) > 1 else 2)
if len(sys.argv) > 2:
    name = sys.argv[2]
else:
    sys.path.insert(0, str(Path(__file__).parent))
    from project import find  # noqa: E402
    name = find(sys.argv[1])["NAME"]
rpt = Path(sys.argv[1]) / "outflow" / f"{name}.timing.rpt"
if not rpt.exists():
    sys.exit(f"TIMING FAIL: {rpt} not found (build did not finish)")
text = rpt.read_text(errors="replace")
row = re.compile(r"^\s*(\S+)\s+(\S+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+\(\w-\w\)\s*$")  # rows may be indented
ok = True
for kind in ("Setup (Max)", "Hold (Min)"):
    if kind + " Clock Relationship" not in text:
        sys.exit(f"TIMING FAIL: no '{kind} Clock Relationship' section in {rpt.name} (report format changed?)")
    sec = text.split(kind + " Clock Relationship", 1)[1].split("\n\n", 1)[0]
    rows = [m.groups() for m in map(row.match, sec.splitlines()) if m]
    if not rows:
        sys.exit(f"TIMING FAIL: no rows parsed under '{kind}' in {rpt.name} (report format changed?)")
    worst = min(rows, key=lambda r: float(r[3]))
    neg = [r for r in rows if float(r[3]) < 0]
    ok &= not neg
    print(f"{kind.split()[0]:5} worst slack {worst[3]} ns ({worst[0]} -> {worst[1]})"
          + (f"  NEGATIVE: {len(neg)} clock pairs" if neg else ""))
print("TIMING", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
