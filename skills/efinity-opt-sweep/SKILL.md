---
name: efinity-opt-sweep
description: "Sweep the place-and-route optimization levels and pick the best one. Use when timing fails with default settings, before seed sweeping."
---

# efinity-opt-sweep

Sweep the place-and-route optimisation levels and pick the best. Use when timing fails with defaults, before a seed sweep.

## Steps
1. Check router iterations in `outflow/<project>.log` of the last build (`Routing Succeeded ... taking N iterations`).
2. Run in the background: `efx_run_pnr_sweep.bat <project>.xml sweep_opt_levels` (`--nJobs 2` before the project name runs two at a time). It tries the three `CONGESTION` and three `TIMING` levels; for `POWER_1/2`, set the level in the project and build.
   **On Efinity 2026.2.305 use this command, not `efx_run_aoe.bat sweep ... opt_lvl`:** place and route needs the level names in upper case, which this command passes (KB-BUILD-002).
3. Read `run_sweep_*/timing.sum.rpt` and pick the best. Identical numbers for every level mean the option was not applied.
4. Set that level in the project and rebuild once.

## Choosing levels
| Situation | Try |
|---|---|
| More than 20 router iterations (hard to route) | `CONGESTION_1/2/3` or `TIMING_1` |
| 20 or fewer | `TIMING_2` / `TIMING_3` |
| Timing already met, want lower power | `POWER_1` / `POWER_2` |

## Rules
- Seeds and levels cannot be swept together: fix the level first, then run efinity-seed-sweep.

## Related
efinity-seed-sweep, efinity-aoe, efinity-closure-options.

## Source
[Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p101-104.
