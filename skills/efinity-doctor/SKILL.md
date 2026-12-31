---
name: efinity-doctor
description: "Check the PC and project are ready: Efinity requirements, tool paths, environment, board connection; map known failures to fixes. Use at session start, after installs, or when a tool fails to launch."
---

# efinity-doctor

Check that this PC and this project can run the Efinity flow, and turn each failure into a concrete fix. Read-only: never install or change system settings yourself (hand that to efinity-install).

## Steps
1. **OS and hardware**: 64-bit Windows 10+, Ubuntu 20.04+ or RHEL 8.8+; at least 8 GB RAM.
2. **Windows runtime**: Visual C++ 2022 x64 redistributable installed; `C:\Windows\System32` on PATH.
3. **Efinity environment**: the shell has run Efinity's `setup.bat` (Windows) or `source <efinity>/bin/setup.sh` (Linux). Check `EFINITY_HOME` is set (Efinity sets it; `EFINITY_DIR` is only this toolkit's way to choose a version) and that `efx_run` (`efx_run.bat` on Windows) is on PATH. Record the Efinity version. Several installed: the toolkit uses the newest unless `EFINITY_DIR` is set; say which one is in use.
4. **RISC-V IDE** (only if the project has a Sapphire SoC): `RISCV_IDE` set or the IDE found under the Efinity folder. Record IDE version, GCC version and OpenOCD version (expect GCC 13.4.0 and OpenOCD 0.11.0 from IDE 2026.1). OpenOCD is in the IDE's `openocd\` folder (e.g. `C:\Efinity\efinity-riscv-ide-2026.1.0.7\openocd\bin\`), not in `toolchain\bin`; `env.cmd` (Linux: `. env.sh`) finds it and prints `OPENOCD=...`. Only `jtag_read.py` and debugging need it: if missing, WARN, not FAIL.
5. **Version pairing**:
   - SoC generated with Efinity 2026.1+ needs RISC-V IDE 2026.1+ (or keep both on 2025.2).
   - Efinity 2026.2 SoCs use the same GCC 13.4.0 as IDE 2026.1. Their guide recommends the latest IDE, which has a newer OpenOCD: suggest it if firmware debugging fails, not for building.
   - A project whose `settings.json` names an older SoC than this Efinity ships needs one upgrade (efinity-build): WARN.
   - Sapphire RV64 needs IDE 2026.1+; High-Performance Sapphire RV32 needs IDE 2023.2.5+.
   - Concurrent debugging needs Efinity 2025.2+ and IDE 2025.2+.
6. **Java**: 64-bit Java 8, or OpenJDK 8/11/17 (`java -version`). Java 17 is not in the guide's list but works with Efinity 2026.1 and 2026.2 (SoC generation and builds tested); report it as OK, not a warning. OpenJDK 24+ is a known issue. Needed for Sapphire SoC configuration.
7. **Simulation tools** (only if simulation is used): `iverilog -V` is 11 or newer; `gtkwave` on PATH.
8. **Board link**: USB driver installed; an FTDI device is visible (use efinix-board to list boards).
9. **Project path**: warn if the project path contains non-ASCII characters. A space is only a note: SoC upgrade, FPGA build, firmware, flashing, QEMU and OpenOCD worked with one (2026.2.305), but hand-typed commands need careful quoting. Warn if the path is long (over about 100 characters).
10. **Logs**: set `EFINITY_COLOR_PRINTING=0` for the session so logs have no colour codes.
11. **IP Manager**: if IP Manager fails to start, check the ports in `app_session.ini` are free.

## Output
One line per check: `OK`, `WARN` or `FAIL` + the value found. For every FAIL, one line with the fix. Stop there; do not continue the user's task until FAILs that block it are fixed.

## Related
efinity-install (fixes), efinix-board (board list), efinity-project-map, efinix-knowledge-base (look the error or question up there first), efinix-docs (`efx_docs.py status` says whether the documentation search server is installed).

## Source
[Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p15-21, p47, p67); [Efinity RISC-V IDE UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-EMBEDDED-IDE) (pages as of v1.0: p4, p12-14, p51).
