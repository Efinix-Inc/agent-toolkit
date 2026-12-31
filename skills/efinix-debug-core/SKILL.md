---
name: efinix-debug-core
description: "Add, size or remove a Logic Analyzer debug core from the command line with the batch mark_debug flow. Use when signals inside the FPGA need probing on the board without the Debug Wizard GUI."
---

# efinix-debug-core

Add, size or remove a Logic Analyzer debug core with the batch `mark_debug` flow (Efinity 2025.1+). To pick signals in the GUI use efinix-debug-wizard; for Virtual I/O use efinix-debug-manual.

## Is a debug core needed?
A core costs block RAM, extra builds, and usually the user's time in the Debugger. If counters or sticky flags read over UART or JTAG can answer the question (words in = words out, overflow flag stays 0), use those and stop here. Use a core when the answer depends on the order of events, clock by clock, or when the counters show a fault but not its cause.

## Steps
1. **Mark signals**: add `(* mark_debug = "true" *)` to the signals in RTL. Keep them from being optimised away with `syn_keep` / `syn_preserve` (efinity-attributes).
   **The RTL marks decide the probes.** Each synthesis rebuilds the list from them, so a probe deleted only in the JSON comes back. To drop a probe, remove its mark. Mark flags and handshakes rather than wide counters.
   **Size it before building:** add up the marked bits and run `python agent-toolkit/tools/bram.py <project-folder> <bits>x<depth>`. One M10K holds 20 bits x 512 samples. On Ti60, 9 probes of 1 bit x 512 took 1 block.
2. Run synthesis once with the core off (`build.cmd <project-folder> <app> skip-ip map-only`); Efinity writes `outflow/debug_profile.mark_debug.json`. If it does not appear, do one full build. **Leave the file there:** Efinity's flow looks for it in `outflow`, and a copy elsewhere makes the debug step stop with a Python error.
3. **Configure**: in the JSON, set `data_depth`, `capture_control`, `input_pipeline` and `jtag_user`, and the clock domain of combinational signals (shown as `Undefined`). In the `<efx:debugger>` block of `<project>.xml`, set `auto_instantiation` to `on` and `profile` to `outflow/debug_profile.mark_debug.json`.
4. Check limits: at most 64 probes x 256 bits; Logic Analyzer clock at least 6 MHz; use a free `JTAG_USER1`/`JTAG_USER2`, different from the Sapphire debug TAP (efinix-debug-profiles).
5. Check in seconds with `python agent-toolkit/tools/fpga.py <project-folder> --check-only` (profile in place, User TAP free), then with `build.cmd ... skip-ip map-only` (fit). Then do the full build, together with the design change being tested. Do not restore `<project>.xml` from git until debugging is finished: that switches the core off. Report the debug core's resource use (efinity-reports).
6. Run the capture and read the result with efinix-debug-capture.
7. **Remove**: remove the `mark_debug` marks, set `auto_instantiation` off in the debugger block, and rebuild. Do this before a release build.

## Rules
- The core's JTAG clock may be missing from the timing report. Say so in the report; do not call it checked.
- Do not use the Efinity Debugger and OpenOCD on the same USB link at the same time unless co-debug is set up (sapphire-co-debug).

## Related
efinix-debug-capture (next), efinix-debug-wizard, efinix-debug-manual, efinix-debug-profiles, efinity-attributes, efinity-reports, sapphire-co-debug.

## Source
[Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p111-126); [Efinity Synthesis UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SYNTH) p33-36 (mark_debug). Probe-list, profile-path and block RAM notes: seen on a Ti60F225 build with Efinity 2026.1.
