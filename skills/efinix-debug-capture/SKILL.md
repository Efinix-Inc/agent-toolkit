---
name: efinix-debug-capture
description: "Run a debug session on the board once a debug core is built in, by script or in the Debugger window: connect, set triggers, capture a waveform, drive Virtual I/O, and fix connection, UUID or profile-mismatch and never-triggers problems. Use when a design with a Logic Analyzer or Virtual I/O core is ready to test."
---

# efinix-debug-capture

Capture signals from the running board and turn the result into an answer. Try the script first: it needs no clicks from the user. Use the Debugger window if the script fails, or if the user wants to look around. Needs a compiled design with a debug core (efinix-debug-wizard, efinix-debug-manual or efinix-debug-core).

## Before connecting (agent)
1. Write down the question the capture must answer, the trigger that shows it, and the expected values.
2. Check that the bitstream is newer than the profile `.json`. If not, rebuild. Do not rely on an old `BUILD PASS` line.
3. Get the design onto the board: efinity-flash for a Sapphire project. For RTL only, the user can use the Debugger's **Program** box: pick the **USB Target**, **Select Image File** `outflow/<project>.bit`, **Start Programming** (lost at power-off).
4. Close anything else that uses JTAG (the Debugger window, OpenOCD, an IDE debug session), unless Shared mode is set up.

## By script (agent)
```
agent-toolkit\tools\efx.cmd la.py <project-folder> <profile.json> info
agent-toolkit\tools\efx.cmd la.py <project-folder> <profile.json> capture <out.vcd> <signal>=R --run "<command that causes the event>"
python agent-toolkit/tools/la.py summary <out.csv>
```
- `<profile.json>` is a path from the current folder or one inside the project folder (`dbg_manual.json`, `outflow/debug_profile.mark_debug.json`).
- `info` proves the connection and lists the signals. Run it first.
- Triggers: `sig=0`, `1`, `R` (rising), `F` (falling), `B` (both); wider signals `sig==N` or `sig!=N`. Also `--pos` (trigger sample), `--count` (Nth match), `--timeout`.
- `--run` solves the shared cable: it arms the core, releases JTAG, runs the command (OpenOCD, `uart.py send`, ...), then reconnects without resetting the core. Leave it out when the event happens by itself.
- `now <out.vcd>` captures at once: use it for a stuck state, or when a trigger never fires.
- `vio` reads the Virtual I/O probes; `press <source> --times 3` pulses a 1-bit source and prints the probes before, during and after.
- Read the `summary`, not the whole `.csv`. A trigger that never fires proves nothing until it has been seen to fire once.
- The script uses an Efinity API that is not documented. If it stops with a Python error after an Efinity update, go to the Debugger window; do not spend time repairing it in the middle of a task.

## In the Debugger window
Ask the user **once**, with everything needed in one message: profile path, User TAP, trigger signal and value, position, depth, and the file name for each capture. Stop there until they answer.

**If the agent causes the event** while the user holds the Debugger, the order matters: the user arms the trigger and confirms *Waiting for Trigger*, and only then the agent sends the command. Expect side effects: a forced overflow left a camera DMA waiting until the board was reset. Do this test last, then restart with `flash.cmd <project-folder> <app> --reboot` and check that the design runs again.

### Logic Analyzer (user)
1. **Options > Waveform Viewer**: choose Efinity Waveform Viewer or GTKWave. If GTKWave is installed, it is the default.
2. Click **Connect Debugger** and open the `la0` tab.
3. **Trigger Setup > Add Trigger Condition**: pick the signal and enter the value in the radix shown, for example `led[5:0]` = `110111` in binary. Conditions combine with AND, OR, NAND or NOR.
4. Optional: *# Trigger* fires on the nth match; leave it at 1 for the first event. In **Capture Setup**, set *Window Data Depth* first (the full depth), then *Trigger Position in Window*: the middle shows both sides, later shows more of what led up to the event. Split the buffer into segments to catch several events.
5. Set **Waveform Path** to the file to keep, and change it before each capture: with *Overwrite* on, the next one replaces the last.
6. Click **Run** to wait for the trigger, or **Run Immediate** to capture now. The waveform opens when the capture is complete.
7. Click **Disconnect Debugger**, so that `flash.cmd` and OpenOCD can use JTAG again. Save the settings on closing to keep the triggers.

With Capture Control built in, **Capture Setup > Basic** stores only samples that meet a condition (for example `valid` = 1), so the buffer covers more time. *Always* stores every clock.

### Virtual I/O (user)
1. Connect and open the `vio0` tab. Probe values update live.
2. Type a source's **Value** and press Enter to drive it.
3. Optional: type the expected value in **Comparator**. Green means match, red means mismatch.
4. Set the sources back to their inactive values before disconnecting.

## Read the result (agent)
After a GUI session, ask for the saved waveform file, or a screenshot or the VIO values. Report the answer to the question from step 1, a short list of signal changes around the trigger, and the next step. For a VCD, summarise it as in efinity-sim.

## Problems
| Symptom | Check, in this order |
|---|---|
| Board not in **USB Target** | Cable, then **Refresh USB Targets**, then the driver (efinity-install) |
| `Cannot get SPI url` (2026.2: `cannot access local variable 'spi'`) when flashing | USB interface 0 (SPI) has the serial driver; nothing was written. `flash.cmd` goes on over JTAG Bridge by itself, which writes the same image; `--mode jtag_bridge` starts there (worked on a Ti60F225 kit). Installing the Efinix libusbK driver on interface 0 (efinity-install) is optional |
| UUID or profile mismatch | 1. Right `.json` imported and right **User TAP** selected (efinix-debug-profiles). 2. Bitstream built after the last Generate. 3. The build reused an old core: Efinity 2026.1 and older can keep the one in the project's `work_dbg` folder when the probe list has not changed. Rename `work_dbg` and rebuild (`fpga.py` reports this after a build). 4. With firmware debugging running, turn on **Shared** (sapphire-co-debug) |
| An armed trigger is lost | Opening a new debug session resets the cores. Arm last; `la.py vio` and `press` leave an armed core alone |
| Virtual reset works once, then all values freeze | The reset also stops the core's clock (the virtual reset rule in efinix-debug-manual) |
| Connects, but the core does not respond | The core's clock is not running (PLL lock, reset) or is below 6 MHz |
| Never triggers | Use **Run Immediate** to see the real values, then check the radix, bit order and AND/OR setting |
| The event is outside the window | Move the trigger position, use Capture Setup, or rebuild with more depth |
| No waveform window | GTKWave is not on `PATH`: add it, or choose the Efinity Waveform Viewer |

**Is it the design or the setup?** Try Efinity's ready-made example `<efinity>/examples/helloworld-dbg_GOLDEN` (VIO and Logic Analyzer already wired in): copy it, compile, program and connect. If it works, the cable, driver and Debugger are fine and the fault is in the project. It targets the Ti60F225 board; since 2025.2, other boards need the device changed and that board's `.isf` imported (efinity-interface). In the Migrate Design dialog for this copy, choose **Create New Design**, because the `.isf` replaces the old interface.

## Related
efinix-debug-wizard, efinix-debug-manual, efinix-debug-core, efinix-debug-profiles, efinity-flash, efinix-board, sapphire-co-debug.

## Source
[Efinity Debugger Tutorial](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TUTORIALDBG) (pages as of v2.1: p5-6, p9-10, p14); Efinity help installed with the software, Debug Perspective (`<efinity>/doc/topics/dbg-perspectives-debug.html`), [Logic Analyzer Perspective and Capture Control, Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) and Logic Analyzer Debug Core (`<efinity>/doc/topics/dbg-la.html`). The "never triggers" and "does not respond" checks are debugging practice. `la.py` is built from scripts that took captures and pressed a virtual reset on a Ti60F225 board with Efinity 2026.1; `info`, `capture`, `summary`, `vio` and `press` tested on a Ti60F225 kit with Efinity 2026.2.305.
