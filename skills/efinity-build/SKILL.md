---
name: efinity-build
description: Build an Efinix FPGA + Sapphire RISC-V project (EVSoC, TinyML or similar) from the command line on Windows or Linux - generate the Sapphire SoC/BSP, run efx_run, check timing, compile one firmware app. Use when asked to build, compile, synthesize or check timing.
---

# Efinity build (Windows and Linux)

One script, `agent-toolkit\tools\build.cmd`, builds everything and prints only PASS/FAIL lines. Do not search the drive for tools: `agent-toolkit\tools\env.cmd` uses the newest `C:\Efinity\20*` and `C:\Efinity\efinity-riscv-ide-*` (set `EFINITY_DIR` / `RISCV_IDE` if the user gave other paths).

**On Linux** every `.cmd` in these skills has a `.sh` twin with the same arguments (`build.sh`, `flash.sh`, `gen_soc.sh`, `qemu_test.sh`, `efx.sh`; `. env.sh` to set up a shell). Run them directly with forward slashes, e.g. `agent-toolkit/tools/build.sh <project-folder> <app>`, and read `\` in paths as `/`. `env.sh` looks for the newest `~/efinity/20*`, `/opt/efinity/20*`, `/usr/local/efinity/20*` and the `efinity-riscv-ide-*` next to them (set `EFINITY_DIR` / `RISCV_IDE` otherwise). Ignore the `cmd.exe //c` forms below on Linux.

Run from the repo root (Git Bash needs `cmd.exe //c` and backslashes):

```
cmd.exe //c "agent-toolkit\tools\build.cmd" <project-folder> <app>
```
e.g. `cam_single\Ti60F225_dsi evsoc_ispExample` (EVSoC), `tinyml_hello_world\Ti60F225_tinyml_hello_world tinyml_ypd` (TinyML).

- `<project-folder>` holds the Efinity project `.xml` (any name: `edge_vision_soc.xml`, `tinyml_soc.xml`); `<app>` is a folder under `embedded_sw\<soc>\software\standalone\`, by name (`gpioDemo`) or with its category folder as Efinity 2026.1 BSPs group them (`gpio/gpioDemo`).
- Optional args: `skip-ip` (Sapphire already generated in this checkout), `skip-fpga` (firmware-only change), `map-only` (synthesis only, then stop: does it fit?).
- Steps: Sapphire generation from `ip\*Sapphire*\settings.json` (SapphireSoc, or EfxSapphireHpSoc_slb on Ti375) → `agent-toolkit\tools\fpga.py` (checks the debug settings, runs `efx_run`, stops after synthesis if the block RAM does not fit, and passes only if this run wrote a new timing report and bitstream) → `agent-toolkit\tools\timing.py` (worst setup/hold slack; FAIL if negative) → `make` in the app folder → `build\<app>.bin`.
- Logs: `<project>\outflow\sapphire_gen.log`, `efx_run.log`, `firmware_<app>.log`. On FAIL read only the tail of the named log.
- The bitstream step takes several minutes; run it in the background if the tool allows and poll.

Report the PASS/FAIL lines and worst slack, not the logs.

## Project made with an older Efinity
`SAPPHIRE FAIL: settings.json asks for efx_soc 3.4.0; this Efinity has 4.0.x` means the SoC must be upgraded once per clone (every EVSoC and TinyML project does on Efinity 2026.2):
1. `gen_soc.cmd <project-folder> --upgrade`, then build with `skip-ip`.
2. From 2026.2 the upgrade renames `embedded_sw\<soc>` to `<soc>_bak` and generates a new folder. The tool copies the project's own apps and libraries back and prints `RESTORED`; check your app is listed. Never build from or commit `<soc>_bak`. In a copy, use a short path (e.g. `.agent-cache\t\<project>`): Windows tools fail on paths over 260 characters, and TinyML apps have deep folders.
3. Keep the upgraded `settings.json` while working: restoring it brings the FAIL back at the next build without `skip-ip`. Commit it only if the user wants the project moved to this Efinity.

To stay on the older Efinity, set `EFINITY_DIR` (e.g. `C:\Efinity\2026.1.132`) before every command. Do not switch versions half-way through a task: resource and timing numbers are only comparable within one version.

After the task: `git checkout -- <project>/ip/<soc>/settings.json <project>/<project>.xml`, and leave generated files uncommitted (`git status`). After an SoC upgrade, keep `settings.json` (step 3 above). Do not restore `<project>.xml` while it holds a change you need: that drops the debugger settings and a changed IP entry. `build.cmd` itself never restores anything. On 2026.2 every build updates version text in the `.xml` and `.peri.xml`, so restoring them makes a saved baseline `STALE`.

## Use as few full builds as possible
A full build takes minutes; the checks below take seconds. The aim for a design change is two builds: one baseline, one with everything in it.
1. **Start clean.** Run `git status`. If it shows work from another task, tell the user: the two changes will end up mixed in the same files and in the baseline numbers. Suggest committing it or using a fresh clone; do not commit, stash or discard it yourself.
2. **Reuse the baseline.** Before changing anything:
   ```
   python agent-toolkit/tools/baseline.py <project-folder> check
   ```
   `BASELINE REUSE`: skip the baseline build. `STALE` or `NONE`: build once, then run `baseline.py <project-folder> save` before the first edit. In a fresh clone, add `--dir <other clone>/.agent-cache/baseline/<project-folder-name>` to use the one saved there.
3. **Put everything in the one build**: the change, its counters or flags, the UART test commands, and a debug core only if one is needed (efinix-debug-core).
4. **Check the fit first** when more than about 90% of the block RAM is in use, or a debug core was added: `build.cmd <project-folder> <app> skip-ip map-only`. Fix the size, then do the full build.
5. **After the build**, `baseline.py <project-folder> compare` prints resources and slack side by side.
6. If the same step fails twice, stop and find the cause before building again.

If `make` fails because the generated `common/*.mk` expects another toolchain prefix or path, read that `.mk` and pass the variable on the `make` line; do not edit generated files.

## Choosing the skip flags
Decide from `git diff --name-only` (or the user's description) and run the smallest build:

| Changed | Arguments |
|---|---|
| Only app sources under `embedded_sw\` | `skip-ip skip-fpga` (firmware only) |
| RTL, SDC, `*.peri.xml` | `skip-ip` (add `map-only` first to check the fit) |
| `ip\*\settings.json`, or a fresh checkout | none (full build) |

## Limits of build.cmd
- Apps must be under `software\standalone\`. For FreeRTOS apps, or to build with `DEBUG=yes` for step debugging, run the firmware step by hand with sapphire-firmware-build.
- Only the first `ip\*Sapphire*` SoC is generated. If the project has several, generate the others the same way with `agent-toolkit\tools\gen_sapphire.py` adapted to that folder, or ask.
- Other IP cores whose `settings.json` changed are not regenerated; regenerate them with efinity-ip.

## Running tools from Git Bash (the only forms that work)
| Run | Git Bash command (from the repo root) |
|---|---|
| A toolkit `.cmd` | `cmd.exe //c "agent-toolkit\tools\build.cmd" <args>` (same for `gen_soc.cmd`, `flash.cmd`, `qemu_test.cmd`) |
| A `.py` that needs Efinity's Python | `cmd.exe //c "agent-toolkit\tools\efx.cmd" <tool.py> <args>` |
| A read-only `.py` tool | `python agent-toolkit/tools/<tool>.py <args>` |
| Anything, on Linux | `agent-toolkit/tools/<name>.sh <args>` or `agent-toolkit/tools/efx.sh <tool.py> <args>` |
Never write `cmd /c "... %EFX_PY% ..."`, `setup.bat && ...` or call `<efinity>\python311\bin\python.exe` directly: Git Bash does not expand `%VAR%`, quoting breaks, and Efinity's Python without `setup.bat` fails with `No module named 'encodings'`. That error always means "use `efx.cmd`".

## Rules
- **Paths:** call toolkit scripts by absolute path or from the repo root (`agent-toolkit\tools\...`). Background shells may start in another folder, so relative paths fail there.
- **Which Python:** the `.py` tools that do not need Efinity (`templates.py`, `trim_project.py`, `soc_ports.py`, `reports.py`, `timing.py`, `memmap.py`, `run_log.py`, `sync_skills.py`, `baseline.py`, `bram.py`) run with any Python 3 (`uart.py` too, if it has pyserial; Efinity's has it, so `efx.cmd uart.py` always works); if `python` is not on PATH, run them through `efx.cmd <tool.py> args` instead. Steps that need Efinity's Python and environment go through the `.cmd` wrappers (`build.cmd`, `gen_soc.cmd`, `flash.cmd`, `qemu_test.cmd`, or `efx.cmd <tool.py> args` for anything else). Never compose `cmd /c setup.bat && %EFX_PY% ...` yourself: the variables are lost and Efinity's Python fails without `setup.bat`.
- `env.cmd` also sets `EFINITY_USER_DIR` (needed by SoC generation) and `build.cmd` sets `BSP` for the firmware makefiles when they are unset; do not set them by hand unless a step still fails.
- After a PASS, `python agent-toolkit\tools\reports.py <project-folder>` prints resources and slack per clock.
- Never "fix" timing by changing a clock period; for negative slack go to efinity-timing.
- On FAIL, hand the named log to efinity-messages instead of pasting it.
- `agent-toolkit\tools\project.py` (project name, device, SoC) and `agent-toolkit\tools\timing.py` (worst slack) also work on their own; efinity-project-map and efinity-timing use them.

## Related
efinity-rtl-lint (before), sapphire-firmware-build, efinity-reports, efinity-timing, efinity-messages, efinity-flash (after), efinity-run-log, efinix-knowledge-base (look the error or question up there first).

## Source
[Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p19, p64-67); [Efinity RISC-V IDE UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-EMBEDDED-IDE) (pages as of v1.0: p15-16, p24-25); scripts tested on EVSoC and TinyML (Ti60). `build.cmd`, `fpga.py` and the SoC upgrade also tested on Ti60F225 with Efinity 2026.2.305; so were `map-only` and `baseline.py`.
