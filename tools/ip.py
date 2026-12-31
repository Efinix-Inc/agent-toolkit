"""List, inspect, change and regenerate the IP Manager cores of an Efinity project (any core except the Sapphire SoC).

Usage:
  python ip.py <project-folder> list                      one line per core: IP, version, how it is in the project, warnings
  python ip.py <project-folder> show <ip>                 parameters, ports and where the core is instantiated
  python ip.py <project-folder> plan <ip> --set KEY=VALUE ... [--free N]
                                                          before a change: parameters old -> new, how each instance is
                                                          wired, block RAM effect, known traps. Changes nothing.
                                                          --free: free memory blocks, when there is no place report
  python ip.py <project-folder> diff <ip>                 ports, parameters and project entry now, against the last backup
  efx.cmd ip.py <project-folder> generate <ip> [--set KEY=VALUE ...] [--upgrade]
                                                          back up, change settings.json, regenerate, then print the diff
  python ip.py <project-folder> backup <ip>               back up by hand, before the user changes the core in the GUI

<ip> is the folder name under ip/. list, show, plan, diff and backup run with any Python 3; generate needs Efinity's Python
and environment, so run it through efx.cmd / efx.sh. The Sapphire SoC has its own tool: gen_soc.cmd / gen_soc.sh.

--set keys must exist in settings.json "conf"; values keep the file's own number and string format.
--upgrade migrates a core made with an older Efinity to the installed IP version.
Backups go to <project>/outflow/ip_backup/<ip>/ (last one only). If generation fails, the core's folder and the
project .xml and .peri.xml are put back.
Prints IP PASS or IP FAIL; REVIEW lines need a decision before the next build.
"""
import argparse
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bram  # noqa: E402
from project import NS, find, set_conf, write_settings  # noqa: E402

RTL = (".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl")


def rtl_file(folder, name):
    return next((folder / (name + e) for e in (".v", ".sv", ".vhd") if (folder / (name + e)).is_file()), None)


def strip_comments(t):
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", t, flags=re.S))


def ports(folder, name):
    """{port: 'input [47:0]'} of the core's top module; None if there is no readable Verilog header."""
    f = rtl_file(folder, name)
    if not f or f.suffix == ".vhd":
        return None
    m = re.search(rf"\bmodule\s+{re.escape(name)}\b\s*(?:#\s*\(.*?\)\s*)?\((.*?)\)\s*;",
                  strip_comments(f.read_text(encoding="utf-8", errors="replace")), re.S)
    if not m:
        return None
    out, kind = {}, ""
    for item in m.group(1).split(","):
        d = re.match(r"\s*(input|output|inout)?\s*(?:(?:wire|reg|logic|signed)\s+)*((?:\[[^\]]*\]\s*)*)(\w+)\s*$", item)
        if not d:
            return None
        if d.group(1) or d.group(2):
            kind = " ".join(x for x in (d.group(1) or kind.split(" ")[0], d.group(2).strip()) if x)
        out[d.group(3)] = kind
    return out


def built_with(folder, name):
    """Parameter values the generated RTL really uses: .KEY (VALUE) in the top module. The <name>_define header is
    not used: it can be stale while the RTL is right."""
    f = rtl_file(folder, name)
    if not f or f.suffix == ".vhd":
        return {}
    m = re.search(rf"\bmodule\s+{re.escape(name)}\b.*?\bendmodule\b",
                  strip_comments(f.read_text(encoding="utf-8", errors="replace")), re.S)
    val = r"""\.(\w+)\s*\(\s*("[^"]*"|-?\d+|\d*'[sS]?[bdhBDH][0-9a-fA-F_]+)\s*\)"""
    return dict(re.findall(val, m.group(0))) if m else {}


def number(v):
    v = str(v).strip().strip('"')
    m = re.fullmatch(r"\d*'[sS]?([bdhBDH])([0-9a-fA-F_]+)", v)
    if m:
        return int(m.group(2).replace("_", ""), {"b": 2, "d": 10, "h": 16}[m.group(1).lower()])
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def settings(folder):
    raw = (folder / "settings.json").read_text(encoding="utf-8")
    cfg = json.loads(raw)
    return cfg, raw, next((x for x in cfg["args"] if isinstance(x, dict)), {})


def registered(xml, name):
    """(listed as IP, listed as plain design file, include path set) in the project .xml."""
    r = ET.parse(xml).getroot()
    as_ip = any(i.get("instance_name") == name for i in r.iter("{%s}ip" % NS["efx"]))
    files = [d.get("name").replace("\\", "/") for d in r.iter("{%s}design_file" % NS["efx"])]
    inc = [q.get("value", "").replace("\\", "/").rstrip("/") for q in r.iter("{%s}param" % NS["efx"])
           if q.get("name") == "include"]
    return (as_ip, any(re.search(rf"(^|/)ip/{re.escape(name)}/{re.escape(name)}\.\w+$", f) for f in files),
            any(re.search(rf"(^|/)ip/{re.escape(name)}$", i) for i in inc))


def instances(proj, name):
    hits = []
    pat = re.compile(rf"^\s*{re.escape(name)}\s*(?:#\s*\(|\w+\s*\(|\w*\s*$)|entity\s+work\.{re.escape(name)}\b", re.I)
    for f in sorted(proj.rglob("*")):
        rel = f.relative_to(proj)
        if f.suffix.lower() not in RTL or rel.parts[0] in ("ip", "outflow", "embedded_sw") or rel.parts[0].startswith("work_"):
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if pat.search(line):
                hits.append(f"{rel.as_posix()}:{n}")
    return hits


def warnings(proj, p, name):
    folder, w = proj / "ip" / name, []
    cfg, _, _ = settings(folder)
    if not rtl_file(folder, name):
        return ["not generated (settings.json only)"]
    as_ip, as_file, _ = registered(proj / p["XML"], name)
    if as_ip and as_file:
        w.append("in the project twice (IP entry and design_file): remove the design_file line")
    if not as_ip and not as_file:
        w.append("not in the project .xml")
    d = built_with(folder, name)
    fam = d.get("FAMILY", "").strip('"')
    if fam and fam.upper() != p["FAMILY"].upper():
        w.append(f"RTL generated for {fam}, project is {p['FAMILY']}: regenerate")
    old = [f"{k} (settings {v}, RTL {d[k]})" for k, v in cfg["conf"].items() if k in d and number(v) != number(d[k])]
    if old:
        w.append("settings.json and RTL differ, not regenerated: " + ", ".join(old))
    return w


def backup(proj, p, name):
    dst = proj / "outflow" / "ip_backup" / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(proj / "ip" / name, dst / "ip")
    for f in (p["XML"], p["NAME"] + ".peri.xml"):
        if (proj / f).is_file():
            shutil.copy2(proj / f, dst / f)
    print(f"BACKUP {dst.relative_to(proj).as_posix()}")
    return dst


def restore(proj, p, name, bak):
    shutil.rmtree(proj / "ip" / name)
    shutil.copytree(bak / "ip", proj / "ip" / name)
    for f in (p["XML"], p["NAME"] + ".peri.xml"):
        if (bak / f).is_file():
            shutil.copy2(bak / f, proj / f)
    print(f"RESTORED ip/{name}, project .xml and .peri.xml")


def changes(old, new):
    for k in sorted(set(old) | set(new)):
        if old.get(k) != new.get(k):
            yield (f"{k}: {old[k]} -> {new[k]}" if k in old and k in new else
                   f"{k}: added ({new[k]})" if k in new else f"{k}: removed (was {old[k]})")


def diff(proj, p, name):
    bak = proj / "outflow" / "ip_backup" / name
    if not bak.is_dir():
        sys.exit(f"IP FAIL: no backup of {name}; run backup before the change")
    folder = proj / "ip" / name
    c0, _, v0 = settings(bak / "ip")
    c1, _, v1 = settings(folder)
    if v0.get("version") != v1.get("version"):
        print(f"VERSION {v0.get('version')} -> {v1.get('version')}")
    for line in changes(c0["conf"], c1["conf"]):
        print("PARAM", line)
    a, b = ports(bak / "ip", name), ports(folder, name)
    where = instances(proj, name)
    if a is None or b is None:
        print(f"REVIEW ports not readable: compare the generated file by hand; instances: {', '.join(where) or 'none found'}")
    else:
        lines = list(changes(a, b))
        for line in lines:
            print("PORT ", line)
        if lines:
            print(f"REVIEW update the instance and the signals on it: {', '.join(where) or 'none found'}")
        else:
            print("PORTS unchanged")
    if registered(bak / p["XML"], name) != registered(proj / p["XML"], name):
        print(f"REVIEW {p['XML']}: the core's entry changed (IP entry, design_file, include path): "
              f"{registered(bak / p['XML'], name)} -> {registered(proj / p['XML'], name)}")
    peri = p["NAME"] + ".peri.xml"
    if (bak / peri).is_file() and (bak / peri).read_bytes() != (proj / peri).read_bytes():
        print(f"REVIEW {peri} changed: check pins, PLLs and blocks (efinity-interface)")
    for w in warnings(proj, p, name):
        print("REVIEW", w)


def quoted(conf, sets):
    """--set values with strings quoted the way settings.json has them; stops on an unknown parameter."""
    bad = [kv for kv in sets if "=" not in kv or kv.partition("=")[0] not in conf]
    if bad:
        sys.exit(f"IP FAIL: not a parameter of this core: {', '.join(bad)}; names: {', '.join(conf)}")
    out = []
    for k, _, v in (kv.partition("=") for kv in sets):
        out.append(f'{k}="{v}"' if str(conf[k]).startswith('"') and not v.startswith('"') else f"{k}={v}")
    return out


def wiring(proj, where):
    """Connected ports of one instance: '.wdata(cam_dma_fifo_wdata)'; empty ones are listed as unconnected."""
    f, _, n = where.rpartition(":")
    text = strip_comments("\n".join((proj / f).read_text(encoding="utf-8", errors="replace").splitlines()[int(n) - 1:][:200]))
    pins = re.findall(r"\.(\w+)\s*\(([^;]*?)\)\s*(?=,|\)\s*;)", text.split(";", 1)[0] + ";")
    return ([f".{a}({' '.join(b.split())})" for a, b in pins if b.strip()], [a for a, b in pins if not b.strip()])


def plan(proj, p, name, v, conf, sets, free=None):
    new = dict(conf)
    new.update(kv.split("=", 1) for kv in quoted(conf, sets))
    for line in changes(conf, new):
        print("PARAM", line)
    where = instances(proj, name)
    for w in where:
        on, off = wiring(proj, w)
        print(f"INSTANCE {w}\n   {' '.join(on)}\n   unconnected: {', '.join(off) or 'none'}")
    if not where:
        print("INSTANCE none found")
    as_ip, as_file, _ = registered(proj / p["XML"], name)
    if as_file and not as_ip:
        print(f"TRAP listed in {p['XML']} as a design_file: generating may add an IP entry too; then remove the design_file line")
    if v.get("name") == "efx_fifo_top":
        size = [(number(c.get("DATA_WIDTH", 0)), number(c.get("DEPTH_2", 0))) for c in (conf, new)]
        if size[0] != size[1] and all(isinstance(x, int) and x > 0 for s in size for x in s):
            print("PORT  data width or datacount_o changes: check every signal and counter wired above")
            kind = "5K" if p["FAMILY"].lower() == "trion" else "10K"
            a, b = (bram.blocks(w, 2 ** d, kind)[0] for w, d in size)
            use = bram.placed(proj, p["NAME"])
            if free is None and use:
                free = use[1] - use[0]
            fit = ("free unknown: no place report. Take used and total from the README resource table and rerun with --free N"
                   if free is None else f"free {free}: " + ("TOO BIG" if b - a > free else "FITS"))
            print(f"BRAM  about {a} -> {b} M{kind} blocks ({b - a:+d}); {fit}")
        if str(conf.get("MODE")) != str(new.get("MODE")):
            print("TRAP MODE changes read timing with no port change: logic that uses rdata or rd_valid_o in the same clock as "
                  "rd_en will corrupt data. Tested fix: skills/efinity-ip/references/fifo.md")
        d = number(new.get("DEPTH_2", 0))
        if isinstance(d, int) and not 4 <= d <= 17:
            print(f"TRAP DEPTH_2={d}: legal depth is 16 to 131072 (DEPTH_2 4 to 17)")
        if "register" in str(new.get("RAM_STYLE")).lower() and d != 4:
            print("TRAP RAM_STYLE registers is only legal at depth 16 (DEPTH_2=4)")
    print("NEXT legal values: the core's user guide or the validation in generate. Nothing was changed.")


def generate(proj, p, name, sets, upgrade):
    if "EFXIPM_HOME" not in os.environ:
        sys.exit("IP FAIL: Efinity environment not set; run through efx.cmd / efx.sh")
    folder = proj / "ip" / name
    sj = folder / "settings.json"
    cfg, raw, _ = settings(folder)
    fixed = quoted(cfg["conf"], sets)
    bak = backup(proj, p, name)
    if sets:
        try:
            for line in set_conf(cfg["conf"], fixed):
                print(line)
        except ValueError as e:
            sys.exit(f"IP FAIL: --set value not a number: {e}")
        write_settings(sj, cfg, raw)
    cwd = os.getcwd()
    try:
        ok, msg = run_ipm(proj, p, sj, upgrade)
    except Exception as e:  # the IP Manager follows a validation error with an unrelated exception
        ok, msg = False, f"{type(e).__name__}: {e} (the first [..._VALIDATE_...] or ERROR line above is the real cause)"
    os.chdir(cwd)
    if not ok:
        print(f"IP FAIL: {name}: {msg}")
        restore(proj, p, name, bak)
        sys.exit(1)
    diff(proj, p, name)
    print(f"IP PASS {name} generated")


def run_ipm(proj, p, sj, upgrade):
    """Same IP Manager calls as gen_sapphire.py. Returns (ok, message)."""
    ipm_bin = Path(os.environ["EFXIPM_HOME"]) / "bin"
    sys.path.insert(0, str(ipm_bin))
    os.chdir(ipm_bin)
    from gui import api_wrapper as aw
    from efx_ipmgr.api_v2 import IPGenerationSetting, IPManagerBackend

    def good(rc):
        return (rc[0] if isinstance(rc, tuple) else rc) == aw.ResultCode.SUCCESS

    s = IPGenerationSetting.load(sj)
    dev, fam = p["DEVICE"], p["FAMILY"]
    xmls = dict(peri_xml_file_path=str(proj / f"{p['NAME']}.peri.xml"), project_xml_path=str(proj / p["XML"]))
    backend = IPManagerBackend.singleton()
    if not backend.is_vlnv_valid(s.vlnv):
        latest = backend.get_latest_vlnv(s.vlnv)
        if latest == s.vlnv:
            return False, f"{s.vlnv.name} is not installed in this Efinity"
        if not upgrade:
            return False, f"made with {s.vlnv.name} {s.vlnv.version}, this Efinity has {latest.version}: rerun with --upgrade"
        print(f"UPGRADE {s.vlnv.name} {s.vlnv.version} -> {latest.version}")
        rc = aw.upgrade_ip(target_vlnv=latest, setting_path=sj, device=dev, family=fam, should_log=False, **xmls)
        return good(rc), f"upgrade returned {rc}"
    aw.refresh_ip_sources(None, s.vlnv, is_clear_state=True, device=dev, family=fam)
    tmpl = aw.get_ip_params(s.vlnv, device_name=dev, family_name=fam, should_log=False)
    rc = aw.generate_ip(vlnv=s.vlnv, params=s.get_formatted_params(tmpl), filesets=s.get_formatted_outputs(),
                        out_path=proj, gen_name=s.gen_name, user_ip_path=proj, setting_path=str(sj),
                        is_del_settings_json=False, should_log=False, project_name=p["NAME"],
                        device_name=dev, family_name=fam, **xmls)
    return good(rc), f"generation returned {rc}"


def main():
    ap = argparse.ArgumentParser(description="IP Manager cores of an Efinity project; see the top of this file")
    ap.add_argument("project")
    ap.add_argument("action", choices=["list", "show", "plan", "diff", "backup", "generate"])
    ap.add_argument("ip", nargs="?")
    ap.add_argument("--set", nargs="+", default=[], metavar="KEY=VALUE")
    ap.add_argument("--free", type=int)
    ap.add_argument("--upgrade", action="store_true")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    p = find(proj)
    names = sorted(q.parent.name for q in proj.glob("ip/*/settings.json"))
    if a.action == "list":
        print(f"PROJECT {p['NAME']} {p['DEVICE']} {p['FAMILY']}")
        for n in names:
            _, _, v = settings(proj / "ip" / n)
            as_ip, as_file, _ = registered(proj / p["XML"], n)
            how = "+".join(x for x, y in (("ip", as_ip), ("design_file", as_file)) if y) or "-"
            soc = "sapphire" in n.lower() or v.get("library") == "soc"
            w = ["Sapphire SoC: use gen_soc"] if soc else warnings(proj, p, n)
            print(f"IP {n}  {v.get('name')} {v.get('version')}  [{how}]" + "".join(f"\n   REVIEW {x}" for x in w))
        return
    if a.ip not in names:
        sys.exit(f"IP FAIL: no ip/{a.ip}/settings.json; cores: {', '.join(names) or 'none'}")
    cfg, _, v = settings(proj / "ip" / a.ip)
    if a.action in ("generate", "backup", "plan") and v.get("library") == "soc":
        sys.exit("IP FAIL: this is the Sapphire SoC; use gen_soc.cmd / gen_soc.sh")
    if a.action == "show":
        print(f"IP {a.ip}  {v.get('name')} {v.get('version')}  sw {cfg.get('sw_version')}")
        print("PARAM", "  ".join(f"{k}={x}" for k, x in cfg["conf"].items()))
        q = ports(proj / "ip" / a.ip, a.ip)
        if q:
            print("PORT ", "; ".join(f"{x} {k}" for k, x in q.items()))
        else:
            print("PORT  not readable (not generated, VHDL, or an unusual header)")
        print("INSTANCES", ", ".join(instances(proj, a.ip)) or "none found")
        for w in warnings(proj, p, a.ip):
            print("REVIEW", w)
    elif a.action == "plan":
        plan(proj, p, a.ip, v, cfg["conf"], a.set, a.free)
    elif a.action == "backup":
        backup(proj, p, a.ip)
    elif a.action == "diff":
        diff(proj, p, a.ip)
    else:
        generate(proj, p, a.ip, a.set, a.upgrade)


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:  # output cut by head
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
