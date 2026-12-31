"""Install and query the Efinix documentation search server (efinix-docs-mcp) without an MCP client.

  efx_docs.py status                                  is it installed, which package and snapshot
  efx_docs.py install [--source DIR] [--python EXE]   clone or update the release repo, install the package and data, run doctor
  efx_docs.py register --client claude-code|codex|json   register the server with an agent (claude-code runs `claude mcp add`; the others print the setting)
  efx_docs.py search "full question" [--clarification X] [--top-k 5] [--json]
  efx_docs.py pinout <package> <pin>                   exact ball / net lookup, e.g. Ti60F225 A1
  efx_docs.py examples "what code you need"            Verilog, SDC and Tcl samples
  efx_docs.py call <tool> '<json args>'                any server tool, raw JSON result

Everything lives in one folder, EFX_DOCS_HOME or ~/.efx-docs-mcp: src/ (the release repo), venv/, data/.
EFX_DOCS_REPO overrides the clone address (for example the SSH form git@github.com:Efinix-Inc/Technical-Content-MCP-Data-Set.git).
The server needs Python 3.11-3.13 (onnxruntime has no wheels for newer Python yet); this script itself runs on any Python 3.8+,
including Efinity's (agent-toolkit/tools/efx.cmd efx_docs.py ...). Prints `DOCS OK`, `DOCS MISSING` or `DOCS FAILED` last.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_URL = os.environ.get("EFX_DOCS_REPO") or "https://github.com/Efinix-Inc/Technical-Content-MCP-Data-Set.git"
SERVER_NAME = "efinix-docs"
PY_OK = ((3, 11), (3, 13))          # inclusive range the server's dependencies support
WIN = sys.platform == "win32"


def home():
    return Path(os.environ.get("EFX_DOCS_HOME") or Path.home() / ".efx-docs-mcp")


def venv_python():
    return home() / "venv" / ("Scripts/python.exe" if WIN else "bin/python")


def data_dirs():
    d = home() / "data"
    return d / "snapshot", d / "models"


def server_env():
    snap, models = data_dirs()
    env = dict(os.environ, PYTHONUTF8="1", EFX_SNAPSHOT_DIR=str(snap), EFX_MODELS_DIR=str(models))
    env.pop("PYTHONHOME", None)     # set by Efinity's env; would stop the venv's Python from finding its packages
    env.pop("PYTHONPATH", None)
    return env


def run(cmd, **kw):
    return subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", **kw)


def done(word, msg, code):
    if word in ("FAILED", "MISSING"):
        print("the Efinix guide (PDF) links in the skills and AGENTS.md still work: carry on with those")
    print(f"DOCS {word}: {msg}")
    sys.exit(code)


# ---------- status ----------
def installed():
    """(package version, snapshot label, snapshot date) or None."""
    py = venv_python()
    snap, _ = data_dirs()
    if not py.exists() or not (snap / "manifest.json").exists():
        return None
    r = run([str(py), "-c", "import importlib.metadata as m; print(m.version('efinix-docs-mcp'))"],
            capture_output=True, env=server_env())
    if r.returncode != 0:
        return None
    man = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
    return r.stdout.strip(), man.get("source_portal_version"), man.get("created_utc")


def cmd_status(_):
    s = installed()
    if not s:
        done("MISSING", f"not installed in {home()} (install with: efx_docs.py install)", 1)
    print(f"home: {home()}\npython: {venv_python()}")
    done("OK", f"efinix-docs-mcp {s[0]}, snapshot {s[1]} ({s[2]})", 0)


# ---------- install ----------
def py_version(exe):
    try:
        r = run([exe, "-c", "import sys; print(sys.version_info[0], sys.version_info[1], sys.executable)"],
                capture_output=True, timeout=30, env={k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")})
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    major, minor, path = r.stdout.strip().split(" ", 2)
    return (int(major), int(minor)), path


def find_python(explicit):
    cands = [explicit] if explicit else []
    local = home() / "python" / ("python.exe" if WIN else "bin/python3")
    cands.append(str(local))
    if WIN and shutil.which("py"):
        for v in ("3.13", "3.12", "3.11"):
            r = run(["py", f"-{v}", "-c", "import sys; print(sys.executable)"], capture_output=True)
            if r.returncode == 0:
                cands.append(r.stdout.strip())
    for name in ("python3.13", "python3.12", "python3.11", "python3", "python"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    seen = []
    for c in cands:
        if not c or c in seen or not Path(c).exists() and not shutil.which(c):
            continue
        seen.append(c)
        if "efinity" in c.lower():          # Efinity's bundled Python can't host a venv
            continue
        v = py_version(c)
        if v and PY_OK[0] <= v[0] <= PY_OK[1]:
            return v[1]
    return None


def get_source(src_arg):
    if src_arg:
        src = Path(src_arg).resolve()
        if not src.is_dir():
            done("FAILED", f"--source {src} is not a folder", 2)
        return src
    if not shutil.which("git"):
        done("FAILED", "git is not on PATH; install Git, or download the release repo and pass --source <folder>", 2)
    src = home() / "src"
    if (src / ".git").exists():
        print(f"updating {src}")
        # A new release can replace the repo's history (0.4.2 did), and then a pull fails. This clone is the
        # installer's own copy, so fetch the latest commit and switch to it, dropping the old release's files.
        r = run(["git", "-C", str(src), "fetch", "--depth", "1", "origin"])
        if r.returncode == 0:
            r = run(["git", "-C", str(src), "reset", "--hard", "FETCH_HEAD"])
        if r.returncode == 0:
            r = run(["git", "-C", str(src), "clean", "-fdx"])
    else:
        print(f"cloning {REPO_URL} -> {src} (about 400 MB)")
        src.parent.mkdir(parents=True, exist_ok=True)
        r = run(["git", "clone", "--depth", "1", REPO_URL, str(src)])
    if r.returncode != 0:
        done("FAILED", f"git could not fetch {REPO_URL} (no network, or GitHub blocked by a proxy or firewall); "
             "with a copy of the repo from elsewhere, pass --source <folder>", 1)
    return src


def verify(src, files):
    sums = {}
    f = src / "SHA256SUMS"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) == 2:
                sums[parts[1].lstrip("*")] = parts[0].lower()
    for p in files:
        want = sums.get(p.name)
        if not want:
            done("FAILED", f"{p.name} is not listed in SHA256SUMS: not installing an unverified file", 1)
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() != want:
            done("FAILED", f"{p.name} does not match SHA256SUMS: download it again", 1)
    print(f"checksums OK ({len(files)} files)")


def newest(pattern, src):
    # compare numbers as numbers, so 0.4.10 sorts after 0.4.2 and G100 after G99
    found = sorted(glob.glob(str(src / pattern)), key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)])
    return Path(found[-1]) if found else None


def cmd_install(a):
    src = get_source(a.source)
    wheel = newest("efinix_docs_mcp-*.whl", src)
    part1 = newest("efx-docs-data-*.tar.gz.part01", src) or newest("efx-docs-data-*.tar.gz", src)
    if not wheel or not part1:
        done("FAILED", f"no efinix_docs_mcp-*.whl or efx-docs-data-* bundle in {src}", 2)
    base = re.sub(r"\.part\d+$", "", part1.name)
    parts = sorted(src.glob(base + ".part*")) or [part1]
    verify(src, [wheel] + parts)
    want_ver = wheel.name.split("-")[1]
    want_label = re.match(r"efx-docs-data-(.+?)\.tar\.gz", base).group(1)
    have = installed()

    py = venv_python()
    if not py.exists():
        base_py = find_python(a.python)
        if not base_py:
            done("FAILED", "no Python 3.11-3.13 found (newer Python is not supported by onnxruntime yet); "
                 "install one, or pass --python <path to python.exe>", 2)
        print(f"creating {home() / 'venv'} with {base_py}")
        r = run([base_py, "-m", "venv", str(home() / "venv")], env=server_env())
        if r.returncode != 0:
            done("FAILED", "could not create the virtual environment", 1)
    if a.force or not have or have[0] != want_ver:
        print(f"installing {wheel.name}")
        cmd = [str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", str(wheel)]
        if (src / "constraints-tested.txt").exists():
            cmd += ["-c", str(src / "constraints-tested.txt")]
        if run(cmd, env=server_env()).returncode != 0:
            done("FAILED", "pip could not install the package (see the error above)", 1)
    else:
        print(f"package {want_ver} already installed")
    snap, models = data_dirs()
    if a.force or not have or have[1] != want_label:
        print(f"installing data {want_label} (about 500 MB unpacked; close agents that run the server first)")
        r = run([str(py), "-m", "efx_docs_mcp", "install-data", "--dest", str(snap.parent), str(part1)], env=server_env())
    else:
        print(f"data {want_label} already installed; checking")
        r = run([str(py), "-m", "efx_docs_mcp", "--snapshot", str(snap), "--models", str(models), "doctor"], env=server_env())
    if r.returncode != 0:
        done("FAILED", "doctor reported a problem (see the FAIL lines above)", 1)
    print("next: register it with your agent (efx_docs.py register --client claude-code|codex|json), then restart the agent session")
    done("OK", f"efinix-docs-mcp {want_ver}, snapshot {want_label}, in {home()}", 0)


# ---------- register ----------
def cmd_register(a):
    if not installed():
        done("MISSING", "install it first: efx_docs.py install", 1)
    snap, models = data_dirs()
    env = {"PYTHONUTF8": "1", "EFX_SNAPSHOT_DIR": str(snap), "EFX_MODELS_DIR": str(models)}
    py = str(venv_python())
    if a.client == "claude-code":
        if not shutil.which("claude"):
            done("FAILED", "the claude command is not on PATH; use --client json and add the setting by hand", 2)
        run(["claude", "mcp", "remove", SERVER_NAME, "-s", "user"], capture_output=True)
        cmd = ["claude", "mcp", "add", SERVER_NAME, "-s", "user"]
        for k, v in env.items():
            cmd += ["-e", f"{k}={v}"]
        cmd += ["--", py, "-m", "efx_docs_mcp", "serve"]
        if run(cmd).returncode != 0:
            done("FAILED", "claude mcp add failed (see above)", 1)
        done("OK", f"registered '{SERVER_NAME}' for all your Claude Code projects; restart the session to load it", 0)
    if a.client == "codex":
        q = lambda s: "'" + s + "'"
        print(f"# add to ~/.codex/config.toml, then restart Codex\n[mcp_servers.{SERVER_NAME}]\ncommand = {q(py)}\n"
              f'args = ["-m", "efx_docs_mcp", "serve"]\n'
              "env = { " + ", ".join(f"{k} = {q(v)}" for k, v in env.items()) + " }")
    else:
        print(json.dumps({"mcpServers": {SERVER_NAME: {"command": py, "args": ["-m", "efx_docs_mcp", "serve"], "env": env}}}, indent=2))
        print("# Claude Desktop: claude_desktop_config.json; Cursor: ~/.cursor/mcp.json; VS Code: .vscode/mcp.json (key 'servers')", file=sys.stderr)
    done("OK", "setting printed; add it to the agent's MCP configuration and restart the agent", 0)


# ---------- queries ----------
def call_tool(tool, args):
    if not installed():
        done("MISSING", "the docs server is not installed (efx_docs.py install); use the guide links instead", 1)
    snap, models = data_dirs()
    r = run([str(venv_python()), "-m", "efx_docs_mcp", "--snapshot", str(snap), "--models", str(models),
             "call", tool, json.dumps(args)], capture_output=True, env=server_env())
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-2000:])
        done("FAILED", f"{tool} failed", 1)
    return json.loads(r.stdout)


def short(t, n):
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[:n] + " ..."


def print_hits(d, key, n):
    print(f"status: {d.get('status')}")
    amb = d.get("ambiguity")
    if amb:
        print(f"ambiguous: {amb.get('question')}\ncandidates: {amb.get('candidates')}  (call again with --clarification <one>)")
    for h in (d.get(key) or []):
        ver = h.get("doc_version") or "no version"
        print(f"\n- {h.get('doc_name')} [{ver}] | {h.get('section_heading') or h.get('table_title') or ''}\n"
              f"  source_path: {h.get('source_path')}  table_id: {h.get('table_id') or '-'}\n  url: {h.get('url')}\n"
              f"  {short(h.get('text') or h.get('description'), n)}")
        for blk in h.get("code_blocks") or []:
            print(f"  --- {blk.get('language')} ---\n{blk.get('code', '')[:n]}")


def cmd_search(a):
    args = {"query": " ".join(a.query), "top_k": a.top_k}
    if a.clarification:
        args["clarification"] = a.clarification
    d = call_tool("search_docs", args)
    if a.json:
        print(json.dumps(d, indent=1))
    else:
        print_hits(d, "hits", 700)
    done("OK", f"search_docs {d.get('status')}, {len(d.get('hits') or [])} hits", 0)


def cmd_pinout(a):
    d = call_tool("get_pinout", {"package": a.package, "pin": a.pin})
    print(json.dumps(d, indent=1) if a.json else "\n".join(short(r.get("text"), 300) for r in d.get("rows") or []) or "no match")
    done("OK", f"get_pinout {d.get('match_count', 0)} rows", 0)


def cmd_examples(a):
    d = call_tool("search_examples", {"query": " ".join(a.query), "top_k": a.top_k})
    if a.json:
        print(json.dumps(d, indent=1))
    else:
        print_hits(d, "samples", 1500)
    done("OK", f"search_examples {d.get('status')}, {len(d.get('samples') or [])} samples", 0)


def cmd_call(a):
    print(json.dumps(call_tool(a.tool, json.loads(a.args)), indent=1))
    done("OK", f"{a.tool} done", 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("status").set_defaults(f=cmd_status)
    i = s.add_parser("install")
    i.add_argument("--source", help="an existing copy of the release repo (default: clone/update it into <home>/src)")
    i.add_argument("--python", help="a Python 3.11-3.13 to build the virtual environment with")
    i.add_argument("--force", action="store_true", help="reinstall the package and data even if the versions match")
    i.set_defaults(f=cmd_install)
    r = s.add_parser("register")
    r.add_argument("--client", choices=["claude-code", "codex", "json"], required=True)
    r.set_defaults(f=cmd_register)
    for name, fn in (("search", cmd_search), ("examples", cmd_examples)):
        q = s.add_parser(name)
        q.add_argument("query", nargs="+")
        q.add_argument("--top-k", type=int, default=5 if name == "search" else 2)
        q.add_argument("--json", action="store_true")
        if name == "search":
            q.add_argument("--clarification")
        q.set_defaults(f=fn)
    pp = s.add_parser("pinout")
    pp.add_argument("package")
    pp.add_argument("pin")
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(f=cmd_pinout)
    c = s.add_parser("call")
    c.add_argument("tool")
    c.add_argument("args", nargs="?", default="{}")
    c.set_defaults(f=cmd_call)
    sys.stdout.reconfigure(line_buffering=True)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
