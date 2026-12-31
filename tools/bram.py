"""Will these memories fit? Estimate block RAM before writing RTL or starting a build. Needs no Efinity.

Usage: python bram.py <project-folder> WIDTHxDEPTH[:tdp][*COUNT] ...      e.g. 12x93800  48x2048  40x512:tdp  10x1024*6
       python bram.py <project-folder> --free N 12x93800                  when there is no place report yet
       python bram.py <project-folder> 48x2048 --replaces 48x1024          changing a memory that is already there
       python bram.py <project-folder> --map                              blocks used after synthesis (map.rpt)

WIDTHxDEPTH is one memory: bits per word x number of words. :tdp = true dual port (two read/write ports: half the
maximum width). For each memory it prints two numbers:
  best        blocks if the memory is split by hand into full-size banks
  one-row     blocks if synthesis covers the whole depth with one row of deep, narrow blocks (it may do this for a
              depth that is not a power of two; 10x6144 became 10 blocks instead of 6 on Ti60)
Free blocks come from outflow/<name>.place.rpt. Prints BRAM FITS, BRAM RISK (fits only as "best") or BRAM TOO BIG
(exit 1). An estimate: confirm with efx_map_ramest or the map report.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from project import find  # noqa: E402

# (words, bits per word) of one block, simple dual port / ROM
SHAPES = {"10K": [(512, 20), (1024, 10), (2048, 5), (4096, 2), (8192, 1)],
          "5K": [(256, 20), (512, 10), (1024, 5), (2048, 2), (4096, 1)]}


def blocks(width, depth, kind, tdp=False):
    """(best, one_row) block counts."""
    shapes = SHAPES[kind][1:] if tdp else SHAPES[kind]
    up = lambda a, b: -(-a // b)
    cost = [0] + [None] * width  # cheapest way to build the first i bits, mixing block shapes
    for i in range(1, width + 1):
        cost[i] = min(cost[max(0, i - w)] + up(depth, d) for d, w in shapes)
    best = cost[width]
    row = next((up(width, w) for d, w in shapes if d >= depth), None)
    return best, max(best, row) if row else best


def placed(proj, name):
    """(used, total) memory blocks from the place report, or None."""
    f = proj / "outflow" / f"{name}.place.rpt"
    m = re.search(r"Memory Blocks:\s*(\d+)\s*/\s*(\d+)", f.read_text(errors="replace")) if f.is_file() else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def mapped(proj, name):
    """Memory blocks in the synthesis report, or None if it cannot be read."""
    f = proj / "outflow" / f"{name}.map.rpt"
    if not f.is_file():
        return None
    n = {}
    for cell, count in re.findall(r"^\s*(EFX_(?:DP)?RAM\w*)\s*:\s*(\d+)\s*$", f.read_text(errors="replace"), re.M):
        n[cell] = int(count)  # the last summary in the file is the final netlist
    return sum(n.values()) if n else None


def main():
    ap = argparse.ArgumentParser(description="Block RAM estimate; see the top of this file")
    ap.add_argument("project")
    ap.add_argument("mem", nargs="*", metavar="WIDTHxDEPTH")
    ap.add_argument("--free", type=int, help="free blocks, when there is no place report")
    ap.add_argument("--replaces", nargs="+", default=[], metavar="WIDTHxDEPTH", help="existing memories that go away")
    ap.add_argument("--map", action="store_true", help="report the blocks used after synthesis")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    p = find(proj)
    kind = "5K" if p["FAMILY"].lower() == "trion" else "10K"
    use = placed(proj, p["NAME"])
    if a.map:
        n = mapped(proj, p["NAME"])
        if n is None:
            print(f"BRAM UNKNOWN: no memory cells found in outflow/{p['NAME']}.map.rpt; read its resource summary")
            return 0
        if not use:
            print(f"BRAM {n} blocks after synthesis; device total unknown (no place report): compare with the data sheet")
            return 0
        print(f"BRAM {n} of {use[1]} blocks after synthesis: " + ("TOO BIG, place and route will fail" if n > use[1] else "FITS"))
        return int(n > use[1])
    if not a.mem:
        ap.error("give at least one WIDTHxDEPTH, or --map")
    best = row = back = 0
    for m, old in [(m, False) for m in a.mem] + [(m, True) for m in a.replaces]:
        g = re.fullmatch(r"(\d+)[xX](\d+)(:tdp)?(?:\*(\d+))?", m)
        if not g or not int(g.group(1)) or not int(g.group(2)):
            ap.error(f"{m}: expected WIDTHxDEPTH[:tdp][*COUNT], for example 12x93800")
        n = int(g.group(4) or 1)
        b, r = blocks(int(g.group(1)), int(g.group(2)), kind, bool(g.group(3)))
        if old:
            back += b * n
            print(f"OLD {m}: frees {b * n} M{kind}")
            continue
        best, row = best + b * n, row + r * n
        print(f"MEM {m}: best {b * n}, one-row {r * n} M{kind}")
    free = a.free if a.free is not None else use[1] - use[0] if use else None
    if free is None:
        print(f"BRAM NEEDS {best - back} to {row - back} more blocks; free blocks unknown: pass --free N (README resource table or a place report)")
        return 0
    src = "--free" if a.free is not None else f"place report: {use[0]} of {use[1]} used"
    free += back
    word = "FITS" if row <= free else "RISK: split into full-size banks by hand" if best <= free else "TOO BIG"
    print(f"BRAM {word}: needs {best} to {row}, free {free} ({src}" + (f"; + {back} from replaced memories)" if back else ")"))
    return int(best > free)


if __name__ == "__main__":
    sys.exit(main())
