---
name: migrate-clocks
description: "Replace vendor clock generators with an Efinix PLL and work out its settings. Use when a ported design has MMCM/PLL/altpll blocks, or changes a clock while running (dynamic reconfiguration, runtime video modes)."
---

# migrate-clocks

Replace vendor clock generators with an Efinix PLL and work out its settings.

## Steps
1. List clock blocks: `MMCME*`, `PLLE*`, `altpll`, `iopll`, `BUFG*`. Record input frequency and every output frequency and phase.
2. Create an Efinix PLL in the Interface Designer (efinity-interface) with the same input; compute multiplier and dividers for each output and report the achieved frequency vs required.
3. Replace the instance in RTL with the PLL's core-side clock and lock signals.
4. Write SDC: clocks and PLL latency using efinity-sdc-write.
5. Check clocks in the timing report match the plan (efinity-timing).

## Clock changed at runtime (`axi_dynclk`, MMCM/PLL DRP ports, Clocking Wizard with dynamic reconfiguration)
Use the PLL Dynamic Reconfiguration core (IP Manager name in efinity-ip, family Foundation) with one stored setting per frequency. Tested on Ti375, Efinity 2026.2.305, with five HDMI pixel clocks.

**Devices:** the core supports only Ti85, Ti135, Ti165, Ti240, Ti375, Tz75, Tz100, Tz200 and Tz325 (`<efinity>/doc/topics/ipmgr-supported-ip-byfamily.html`). On any other device, including Ti60 and Ti180, tell the user before starting: this method does not apply.

1. Move every other clock off that PLL first: its outputs stop while it relocks. Its lock signal must not reset the CPU either.
2. Turn on dynamic reconfiguration for the PLL and connect its config pins (efinity-interface). Efinity ships an example design next to the core (`source_exp`).
3. Constrain the clock for the **fastest** setting.
4. Hold the logic on that clock in reset during the change; release it after lock.
5. Measure the clock in the FPGA (count its cycles against a fixed clock) and compare with the target. Take the expected frequencies from the PLL calculator, not from `*.dyn_cfg.rpt` (KB-TOOL-004).

## Rules
- Exact primitive and interface mappings need the Efinix Titanium [Primitives](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TIPRIM) and [Interfaces](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TiINTF) UGs: if they are not available, mark the mapping `to confirm` instead of guessing.
- If an output frequency cannot be reached exactly, report the error in ppm and ask before accepting it.

## Related
efinity-interface, efinity-ip, efinity-sdc-write, migrate-constraints.

## Source
Intel AN 307 (vendor port structure); Efinix Titanium [Primitives](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TIPRIM) and [Interfaces](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TiINTF) UGs (needed for exact mappings); [Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p14-28.
