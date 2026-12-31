---
name: efinity-aoe
description: "Run the Automated Option Explorer to search synthesis and place-and-route options for the best fmax. Use first when a design is far from meeting timing, before optimization or seed sweeps."
---

# efinity-aoe

Run the Automated Option Explorer (AOE) to search synthesis and place-and-route options for the best fmax. Use first when a design is far from meeting timing.

## Steps
1. Back up `<project>.xml` to `<project>.xml.bak`.
2. Check disk space and cores: each run needs about one compile's runtime and disk; each parallel job needs about 8 cores.
3. Run in the background: `efx_run_aoe.bat run -x <project>.xml -r <recipe>` (Linux: `efx_run_aoe.py`).
   - Built-in recipes: `tiny`, `quick`, `regular`, `long`, `ultralong` (see them with `efx_run_aoe.bat recipe_info -l`). `long` and `ultralong` also sweep `opt_lvl`, which multiplies the runs. On Efinity 2026.2.305 use a custom recipe with the same sections except `opt_lvl` (`recipe_info -s <recipe>` shows them) and sweep the levels with efinity-opt-sweep. AOE adds one extra compile first.
   - Custom recipe file sections: `seq_opt`, `syn_mode`, `syn_ret`, `dp_efft`, `seed`, e.g.
     ```
     [syn_mode]
     values = "speed", "area"
     [seed]
     values = 10
     ```
   - Leave `opt_lvl` out on Efinity 2026.2.305: sweep the levels with efinity-opt-sweep, then set the best one in the project (KB-BUILD-002).
   - Optional area limit factor to reject results that grow too much (2026.2+: `--area_limit_factor`).
4. Read `run_AOE*/AOE_results.rpt`: table of option sets vs fmax and area. Its FMAX is the geometric mean over all clocks, so check the worst slack of the winner in its own `timing.rpt`.
5. Apply the winner from `run_AOE*/<project>.finalized.xml` (after the user agrees), rebuild once to confirm.

## Rules
- Ask before starting: it can take hours.
- Keep the `.bak` until the user accepts the result.

## Related
efinity-opt-sweep, efinity-seed-sweep, efinity-project-settings.

## Source
[Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p90-95.
