# Knowledge base: TOOL (install and environment)

Entries use the format in `../SKILL.md`. IDs are `KB-TOOL-nnn`; next free number: 005.

### KB-TOOL-001: Efinity's Python fails with `No module named 'encodings'`
- **Symptom:** `Fatal Python error: init_fs_encoding: failed to get the Python codec of the filesystem encoding` followed by `ModuleNotFoundError: No module named 'encodings'`.
- **Applies to:** Efinity 2026.1 and 2026.2 (bundled Python 3.11), Windows; any project.
- **Cause:** `<efinity>\python311\bin\python.exe` was run without Efinity's `setup.bat`, so `PYTHONHOME` is not set.
- **Solution:** Run the tool through `agent-toolkit\tools\efx.cmd <tool>.py <args>` (Linux: `agent-toolkit/tools/efx.sh`). Never call Efinity's `python.exe` directly or compose `setup.bat && ...` by hand.
- **Fixed in:** n/a (expected behaviour of the bundled Python).
- **Verified:** Efinity 2026.1, Windows 11, 2026-12.
- **Source:** Toolkit practice (not from an Efinix user guide).

### KB-TOOL-002: Java 17 reported as unsupported
- **Symptom:** efinity-doctor or a checklist flags OpenJDK 17 because the user guide lists Java 8 / OpenJDK 8 and 11.
- **Applies to:** Efinity 2026.1 and 2026.2.
- **Cause:** The guide's list is older than the tested range.
- **Solution:** None needed: report Java 17 as OK. Do not use OpenJDK 24 or newer (see efinity-doctor); use 8, 11 or 17.
- **Fixed in:** n/a (documentation gap).
- **Verified:** SoC generation and builds with Java 17 and Efinity 2026.1, as recorded in efinity-doctor; again with Efinity 2026.2.305, 2026-12.
- **Source:** Toolkit practice (not from an Efinix user guide); see efinity-doctor.

### KB-TOOL-003: Another Python fails with `SRE module mismatch` after Efinity's setup
- **Symptom:** `AssertionError: SRE module mismatch`, with file paths under `<efinity>\python311\Lib`, from a Python that is not Efinity's (for example an MCP server that closes its connection at start).
- **Applies to:** Windows, any Efinity version.
- **Cause:** `setup.bat` or `env.cmd` was run in that Command Prompt. It sets `PYTHONHOME` for the whole window, so every other Python loads Efinity's library.
- **Solution:** Open a new Command Prompt and start the program (or the agent) there. The toolkit's `.cmd` tools set Efinity up for themselves; to look at the environment use `cmd /c agent-toolkit\tools\env.cmd`.
- **Fixed in:** n/a (expected behaviour).
- **Verified:** Efinity 2026.2.305, Windows 11, 2026-12 (cause seen in the traceback).
- **Source:** Toolkit practice (not from an Efinix user guide).

### KB-TOOL-004: `*.dyn_cfg.rpt` and the PLL calculator show different frequencies for a reconfigurable PLL
- **Symptom:** The report lists other frequencies than the ones requested, for example 16.75 MHz instead of 25.175 MHz.
- **Applies to:** PLL dynamic reconfiguration on Ti375, Efinity 2026.2.305. Other devices not checked.
- **Cause:** The report and the calculator count the swallowing divider differently. The clock measured on the board matches the calculator.
- **Solution:** Use the calculator's settings and measure the clock in the FPGA. Five settings measured on the board (25.197, 40.000, 74.242, 108.001, 148.530 MHz) all matched the calculator.
- **Verified:** Ti375C529 kit, Efinity 2026.2.305, 2026-12.
- **Source:** Board measurement (not from an Efinix user guide).
