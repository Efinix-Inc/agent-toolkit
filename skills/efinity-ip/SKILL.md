---
name: efinity-ip
description: "Change, add, upgrade or remove any IP Manager core (FIFO, DMA, MIPI, HyperRAM, DDR, Ethernet, UART and others): set parameters, regenerate, compare ports, fix the instance and rebuild; and look up which Efinix IP replaces a Xilinx, Intel or Lattice IP. Use when an IP parameter must change, generated IP is out of date, or a port needs an Efinix equivalent (including CORDIC, divider and square root). Not for the Sapphire SoC or for changing the memory type."
---

# efinity-ip

One procedure for every IP Manager core. What differs per core (clocks, pins, SDC, firmware, user guide) is looked up in [references/ip-families.md](references/ip-families.md).

`ip/<name>/settings.json` is the source. The RTL beside it (`<name>.v` or `.sv`, `<name>_define.vh` or `.svh`, `<name>_tmpl.v`; 2026.2 writes `<name>_tmpl.sv` and `.vhd`) is generated from it.

**Sapphire SoC:** use `gen_soc.cmd --set` (efinity-build, efinity-project-new) instead.

## Find the Efinix IP for a vendor IP
Look in `references/ip-families.md`, then confirm it in the IP Catalog of the installed Efinity version. Write `no Efinix IP` only after both; otherwise write `to confirm`. Then compare widths, latency, valid/ready style and data format (for example RGB or BGR, samples per clock): these differences compile cleanly and fail only on the board.

## Change a core
Run from the repo root. Only `generate` needs Efinity (through `efx.cmd`, Linux `efx.sh`); the other commands need any Python 3 and change nothing in the design.

1. **Start clean:** note what `git status` shows, so the IP change stands alone, and check for a reusable baseline build (`python agent-toolkit/tools/baseline.py <project-folder> check`; see efinity-build). Commit only if the user asked for it; do not restore `<project>.xml` from git (the clean-up advice in efinity-build) while the change is uncommitted, or the core's project entry is lost.
2. **Plan with one command.** It replaces separate searches for the settings, the instance and the block RAM count:
   ```
   python agent-toolkit/tools/ip.py <project-folder> plan <ip> --set KEY=VALUE KEY=VALUE
   ```
   If it says `free unknown`, add `--free N` (free block RAMs, from the repo's README resource table). Use `list` for core names and `show <ip>` for parameter names. Handle each `TRAP` and `BRAM` line **before** generating: a build is the expensive way to find them.
3. **Read only the core's row** in `references/ip-families.md`; for a FIFO also [references/fifo.md](references/fifo.md) (limits, and a tested fix for FWFT to STANDARD). Reuse a tested fix instead of designing and simulating your own, and open its user guide only for a parameter whose legal values are unclear.
4. **Report the plan**: parameters `old -> new`, RTL edits, block RAM, risks. Then carry on, unless the user asked to approve it.
5. **Generate:**
   ```
   cmd.exe //c "agent-toolkit\tools\efx.cmd" ip.py <project-folder> generate <ip> --set KEY=VALUE KEY=VALUE
   ```
   It makes a backup, generates, and prints what changed. On `IP FAIL` it puts the old files back: fix the first validation error it printed.
   **GUI fallback** (the script fails, or the user prefers it): run `ip.py <project-folder> backup <ip>`; the user right-clicks the core in the Project pane > **Configure**, changes it and clicks **Generate**; then run `ip.py <project-folder> diff <ip>`.
6. **Act on the output:**
   | Line | Do |
   |---|---|
   | `PORT` | Update every instance listed, and the width of the signals, counters and state machines on those ports. `<name>_tmpl.v`, if generated, shows the new instance |
   | `PORTS unchanged` | Still check behaviour: latency, FIFO mode or thresholds can change without a port change |
   | `REVIEW ... in the project twice` | Remove the `design_file` line for `ip/<name>/<name>.*` from `<project>.xml`; keep the IP entry |
   | `REVIEW ... .peri.xml changed` | Check pins, PLLs and blocks (efinity-interface) |
   | `REVIEW ... not regenerated` | `settings.json` and the RTL disagree: ask which is right before generating |
7. **Do the core's "also check" items** from its row.
8. **Verify, cheapest check first.** Lint the edits (efinity-rtl-lint). If block RAM is tight, synthesize only and stop if it does not fit:
   ```
   cmd.exe //c "agent-toolkit\tools\build.cmd <project-folder> <app> skip-ip map-only"
   ```
   Then one full build, `cmd.exe //c "agent-toolkit\tools\build.cmd <project-folder> <app> skip-ip"`, and compare it with the saved baseline (`baseline.py <project-folder> compare`). Leave out `skip-ip` for the first build of a fresh clone, because the Sapphire SoC is not generated yet. These are the exact commands; there is no need to read the scripts' source.

## Other jobs
| Job | How |
|---|---|
| Upgrade after a new Efinity release | `generate <ip> --upgrade`, one core at a time. Read the new guide's revision history |
| Add a core | The user creates it in the IP Catalog. Without the GUI, follow Efinity's own example `<efinity>/project/example_scripts/ipm/example_fifo.py`. Do not add the generated file as a design file; the tool registers it |
| Second copy with other settings | The user picks **Import IP**, selects the first core's `settings.json`, and gives a new module name |
| Remove a core | Remove its instances first, then the user right-clicks it > **Remove** (this deletes its folder) |
| Replace an end-of-life core | See the end-of-life table in the reference, then treat it as remove + add |

## Rules
- `generate` also rewrites the layout of `<project>.xml`, and can fill in an empty or wrong `FAMILY` (in `_define.svh`, and `.FAMILY ("")` in the wrapper; on EVSoC's FIFOs the code only tests for `TRION`, so empty and `TITANIUM` build the same hardware). Neither is a design change: keep the diff small, but do not undo a changed IP entry or debugger setting.
- `generate` rewrites files the repo may track: `<name>.sv` (or `.v`), `<name>_define.svh` and `settings.json`, even when only one parameter changed. Expect them in `git diff` and keep them together.
- Never edit generated RTL or headers: the next generation overwrites them.
- Never guess a parameter name or value. Names come from `show`, legal values from the guide or the IP Manager's own validation.
- In a report, name only the skills whose `SKILL.md` you really opened.
- Change one core per build, so a new failure has one cause.
- Keep the module name. Renaming it breaks every instance.
- `settings.json`, the generated RTL (if the repo tracks it) and `<project>.xml` belong in the same commit. Leave `ip/<name>/ipm/`, `settings.checksum` and `*_tmpl.*` (written by 2026.2) out of it.

## Output
Table: core, parameters `old -> new`, ports changed, files edited, timing and resources before and after.

## Related
efinity-external-memory, efinity-build, efinity-interface, efinity-sdc-write, efinity-cdc, efinity-rtl-lint, efinity-sim, efinity-vcs, migrate-ip (vendor IP to Efinix IP).

## Source
Efinity help installed with the software: Generated Files (`<efinity>/doc/topics/ipmgr-generated-files.html`), Instantiating IP (`<efinity>/doc/topics/ipm-add2project.html`), Managing IP (`<efinity>/doc/topics/ipmgr-managing-ip.html`), [Efinity Python API](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-PYAPI). `ip.py`: `list`, `show` and `plan` tested on EVSoC and TinyML; `generate` used on a real Efinity 2026.1 and 2026.2.305 for one FIFO change on Ti60F225; `backup`, `diff` and the rollback after a failed generation tested only with a stand-in for the IP Manager.
