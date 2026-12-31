---
name: efinity-closure-options
description: "Tune place-and-route and arithmetic options for timing closure: beneficial skew, packing level, placer effort and wide-multiplier settings. Use when sweeps alone don't close timing."
---

# efinity-closure-options

Tune place-and-route and arithmetic options for timing closure when sweeps alone do not close timing.

## Options
| Option | Notes |
|---|---|
| `--beneficial_skew off/on` | Titanium/Topaz, on by default |
| `--packing_level AUTO/NONE/MINIMAL/BASIC/L1/L2/L3` | Enhanced XLR devices (e.g. Ti125). Default `AUTO` from 2026.2, `L1` before (no `AUTO`) |
| `--placer_effort_level 1-5` | Higher = longer runtime |
| `--print_critical_path N` | More critical paths in the report |
| `--classic_flow` | Fall back to the classic flow for comparison |
| `--mult-auto-pipeline` | Wide multipliers |
| `--mult-decomp-retime 0/1/2` | Wide multipliers; add output registers |
| `--max-cc-dsp48=2` | Limit DSP cascade |
| `--small-adder-limit 0`, `--small-mult-limit 0` | Force 19x19 / 20x20 multipliers into DSP |

`--classic_flow`, `--max-cc-dsp48`, `--small-adder-limit` and `--small-mult-limit` come from the Timing Closure guide and are not in the project option lists of 2026.1 or 2026.2 (`<efinity>/bin/efx_*_options.xml`): try one only after the listed ones, and check the log accepted it.

## Steps
1. Start from the efinity-timing diagnosis (what limits fmax).
2. Pick one option that addresses it; set it in the project (efinity-project-settings), rebuild.
3. Compare across 3+ seeds (efinity-seed-sweep), not a single run.

## Related
efinity-timing, efinity-project-settings, efinity-seed-sweep.

## Source
[Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p95-103, p109.
