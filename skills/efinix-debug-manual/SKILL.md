---
name: efinix-debug-manual
description: "Add Virtual I/O or Logic Analyzer cores by hand with the Debugger's Profile Editor and wire them into the top RTL. Use to drive internal signals from the PC (virtual buttons, resets, mux selects), read live values, or probe signals the Debug Wizard cannot take."
---

# efinix-debug-manual

Create a debug profile in the Profile Editor, then instantiate its core in the top RTL. This is the only flow that gives a Virtual I/O (VIO) core. The user makes the profile in the GUI; the agent plans the signals and edits the project.

**Size a Logic Analyzer's capture buffer first.** (A VIO has none.) It is stored in block RAM: total probe bits x buffer depth. A nearly full design cannot take a debug core at all, and a full build only finds that out at the end:
```
python agent-toolkit/tools/bram.py <project-folder> <total probe bits>x<buffer depth>
```
Leave a few blocks spare, because the estimate leaves out the core's own overhead. If it does not fit, use fewer probe bits or less depth.

## Steps
1. **Agent: plan the cores** and give the user this table, filled in with the exact RTL names and widths:

   | Core | Name | Type | Width | Initial value |
   |---|---|---|---|---|
   | `vio0` | `led` | Probe (design -> PC) | 6 | |
   | `vio0` | `vio_reset` | Source (PC -> design) | 1 | inactive level |
   | `la0` | `led` | Probe | 6 | |

   A VIO shows current values and has no waveform; a Logic Analyzer records them over time. One profile can hold both. VIO limits: 64 probes, 64 sources, 256 bits each. Logic Analyzer limits: efinix-debug-core.
2. **User: make the profile.** Click **Open Debugger**, open **Perspectives > Profile Editor**, type a **Profile name**, use **Add Debug Core** (Virtual I/O or Logic Analyzer), add the probes and sources, then click **Generate** and close the Debugger. This writes `<profile>.json`, `<profile>_top.v` and `<profile>_TEMPLATE.v` / `.vhd` in the project folder.
3. **Agent: turn off auto-instantiation** (`auto_instantiation` = `off` in `<efx:debugger>`) if the project was using the wizard or `mark_debug` flow. To keep both, use efinix-debug-profiles.
4. **Agent: add the file** `<profile>_top.v` as an `<efx:design_file>` in `<project>.xml`.
5. **Add a JTAG User Tap block** on a free TAP (table in efinix-debug-profiles), through efinity-interface or by the user: Interface Designer > **JTAG User Tap** > **Create Block** > **JTAG Resource** > **Generate Interface Output Files**. Generating the files also writes the block's SDC constraints.
6. **Agent: edit the top RTL.**
   - Add the block's 11 pins as top-level ports, named as in `<project>.peri.xml`: `CAPTURE DRCK RESET RUNTEST SEL SHIFT TCK TDI TMS UPDATE` are inputs, `TDO` is an output.
   - Declare a wire for each VIO source and merge it into the logic it controls.
   - Copy the instance from `<profile>_TEMPLATE.v` and connect every port:

   ```verilog
   wire vio_reset;
   wire core_rst = board_rst | vio_reset;      // the real input still works; never feed this to a PLL reset

   dbg_manual_edb_top dbg_manual_edb_top_inst (
       .bscan_CAPTURE (jtag_inst2_CAPTURE),    // ... all 11 bscan_* pins
       .bscan_TDO     (jtag_inst2_TDO),
       .vio0_clk      (clk),                   // replaces $INSERT_YOUR_CLOCK_NAME
       .vio0_led      (led),
       .vio0_vio_reset(vio_reset),
       .la0_clk       (clk),
       .la0_led       (led)
   );
   ```
7. Run a full compile (efinity-build; `skip-ip` on a Sapphire project), then continue with efinix-debug-capture.

## Rules
- Take the module name, port names and template from the generated file; they follow the profile name and can differ between Efinity versions.
- The template names a JTAG block by its TAP (`jtag_inst1` for USER1, `jtag_inst2` for USER2). Check that it is your new block's name in the interface, not the SoC's.
- Clock each core from the clock domain of the signals it probes. For signals in different domains, add one core per domain.
- **A virtual reset must not stop its own core.** The VIO needs its clock to receive the release, so a reset that reaches the PLL behind that clock works once and then hangs until the board is reprogrammed. Boards often use one pin for both the logic and the PLLs (EVSoC's `i_arstn` does):
  1. List every use of the reset: `grep -n "<reset>" <top>.v <project>.peri.xml`.
  2. Leave the PLL resets on the board pin only. Use the combined reset for everything else, including PHY and SoC resets.
  3. Synchronise the source, and stretch it (EVSoC used about 84 ms) so that a short press resets every clock domain.
  4. Add probes that show life after release: the reset state, a "configured" flag, and a frame or heartbeat counter.
  5. Prove it with at least 3 presses in one connection (`la.py ... press`, efinix-debug-capture). One press proves nothing.
- OR or mux a VIO source with the original signal, never replace it, and give it an inactive initial value so the design runs normally with no Debugger connected.
- After any change to the profile, repeat Generate, update the instance and recompile. The `.json` and the core in the bitstream are a matched pair.
- Do not restore `<project>.xml` from git (the clean-up advice in efinity-build) until debugging is finished: that drops the file added in step 4.
- `bram.py` counts the blocks of the last build, including a debug core already in it: add those back when you replace that core.
- To remove the cores, undo steps 4-6 and rebuild.

## Related
efinix-debug-capture (next), efinix-debug-profiles, efinix-debug-wizard, efinity-interface, efinity-build.

## Source
[Efinity Debugger Tutorial](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TUTORIALDBG) (pages as of v2.1: p6-9); Efinity help installed with the software, Virtual I/O Debug Core (`<efinity>/doc/topics/dbg-vio.html`) and Logic Analyzer Debug Core (`<efinity>/doc/topics/dbg-la.html`). The OR/mux and one-core-per-domain rules are design practice. The reset rule was used on a Ti60F225 EVSoC board: 4 presses, video back each time.
