---
name: efinix-debug-wizard
description: "Add a Logic Analyzer with the Efinity Debug Wizard: the user picks signals from the netlist and the core is inserted automatically, with no RTL edits. Use when signals deep in the hierarchy need probing, or to review signals already marked with mark_debug."
---

# efinix-debug-wizard

Add a Logic Analyzer core with the Debug Wizard. The wizard creates the profile, inserts the core, connects the nets and adds the JTAG User Tap block. The user runs the GUI; the agent prepares the project and checks the result.

## Pick the right flow first
If counters or flags read over UART can answer the question, no core is needed (first section of efinix-debug-core).

| Need | Skill |
|---|---|
| Watch signals, pick them in the GUI, no RTL edits | this skill |
| Watch signals, command line only | efinix-debug-core (`mark_debug`) |
| Drive signals from the PC (Virtual I/O) | efinix-debug-manual |
| More than one profile in the design | efinix-debug-profiles |

**Size the capture buffer first.** It is stored in block RAM: total probe bits x buffer depth. A nearly full design cannot take a debug core at all, and a full build only finds that out at the end:
```
python agent-toolkit/tools/bram.py <project-folder> <total probe bits>x<buffer depth>
```
Leave a few blocks spare, because the estimate leaves out the core's own overhead. If it does not fit, use fewer probe bits or less depth. Count signals that carry `mark_debug` in RTL too.

## Steps
1. **Agent:** choose a free JTAG User TAP (table in efinix-debug-profiles).
2. **Agent:** synthesize only; the wizard needs the post-map netlist, not a full compile: `build.cmd <project-folder> <app> skip-ip map-only` (or `--flow map`, as in efinity-sim).
3. **User**, in Efinity: click **Debug Wizard** in the main icon bar, then:
   1. Set the buffer depth, and turn on Capture Control only if samples must be filtered. Both cost resources.
   2. Set **JTAG USER TAP** to the TAP from step 1.
   3. Set **Signals from**: *Elaborated Netlist* (pre-map) or *Post-Map*. Filter the list with a regular expression and move signals across with `>>`.
   4. Set each **Probe Type**: *DATA AND TRIGGER* (default), data only, or trigger only (not shown in the waveform).
   5. Click **Next**, leave **Enable "Auto Instantiation"** on, click **Finish**.
4. **Agent:** check `<project>.xml`: in `<efx:debugger>`, `auto_instantiation` is `on` and `profile` is `debug_profile.wizard.json`.
5. **Agent:** run `python agent-toolkit/tools/fpga.py <project-folder> --check-only` (profile present, User TAP free) and a `map-only` build (fit), then a full compile (efinity-build; `skip-ip` on a Sapphire project) and report resources and slack against the last build without the core.
6. Continue with efinix-debug-capture.

## Problems
| Symptom | Cause and fix |
|---|---|
| Signal missing from *Post-Map* | Optimised away or renamed: look in *Elaborated Netlist*, or keep it (efinity-attributes) |
| Clock domain is *Undefined* | No clock drives the signal in the post-map netlist: probe it through efinix-debug-manual |
| Placement error on the JTAG resource | The TAP is already used, often by the Sapphire SoC: rerun the wizard with the other TAP. Both taken (SoC and a manual core): add the probes to the manual profile (efinix-debug-manual) |
| Core missing after a rebuild | `auto_instantiation` is `off`, or `<project>.xml` was restored from git |

## Rules
- Signals marked with `mark_debug` appear in the wizard. Rerun it after changing which signals are marked.
- Do not restore `<project>.xml` from git (the clean-up advice in efinity-build) until debugging is finished: that removes the debugger settings.
- To remove the core, set `auto_instantiation` to `off` and rebuild.

## Related
efinix-debug-capture (next), efinix-debug-profiles, efinix-debug-manual, efinix-debug-core, efinity-build.

## Source
[Efinity Debugger Tutorial](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TUTORIALDBG) (pages as of v2.1: p3-4, p12); Efinity help installed with the software, Debug Wizard (`<efinity>/doc/topics/dbg-wizard.html`) and [mark_debug, Efinity Synthesis UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SYNTH) p33-36. The git-restore rule is toolkit practice.
