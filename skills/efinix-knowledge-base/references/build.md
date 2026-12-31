# Knowledge base: BUILD

Entries use the format in `../SKILL.md`. IDs are `KB-BUILD-nnn`; next free number: 004.

### KB-BUILD-001: Example app not found in an Efinity 2026.1 BSP
- **Symptom:** `FAIL: no app gpioDemo under ...\software\standalone` although the app exists.
- **Applies to:** Efinity / RISC-V IDE 2026.1 BSPs, which group example apps in category folders (`standalone\gpio\gpioDemo`).
- **Cause:** Older toolkit versions only looked one folder deep.
- **Solution:** Update the toolkit; pass the app by name (`gpioDemo`) or with its category (`gpio/gpioDemo`). By hand, run `make` in the app's own folder.
- **Fixed in:** agent-toolkit tools since 2026-12.
- **Verified:** Ti375C529 Development Kit, Efinity 2026.1, 2026-12.
- **Source:** Toolkit practice (not from an Efinix user guide).

### KB-BUILD-002: Every optimisation level gives the same timing in an AOE sweep
- **Symptom:** `Ignoring option "optimization_level=timing_3" as it is not a valid optimization level [FlowMsg::InvalidOptimizationLevel]`, or identical slack for every level in `AOE_results.rpt`.
- **Applies to:** Efinity 2026.2.305, `efx_run_aoe` with `opt_lvl` (sweep or recipe).
- **Cause:** Place and route accepts level names in upper case only. Lower-case names, as `opt_lvl` uses, are not applied and the run uses the default level.
- **Solution:** Sweep levels with `efx_run_pnr_sweep.bat <project>.xml sweep_opt_levels` (efinity-opt-sweep). Leave `opt_lvl` out of recipes.
- **Verified:** Ti60F225 project, Efinity 2026.2.305, 2026-12: `efx_run_pnr_sweep` applied each level.
- **Source:** Toolkit practice (not from an Efinix user guide).

### KB-BUILD-003: `make` stops with `soc.mk: No such file or directory`
- **Symptom:** `../../../bsp//include/soc.mk: No such file or directory` from `make` or `make clean`.
- **Applies to:** Sapphire BSPs, building by hand.
- **Cause:** `BSP` is not set, so the makefile's path to the BSP is empty.
- **Solution:** Pass `BSP=efinix/<dir under bsp/efinix>`, normally `BSP=efinix/EfxSapphireSoc`, on `make clean` too. `build.cmd` sets it.
- **Fixed in:** n/a (expected behaviour).
- **Verified:** Ti60F225 project, Efinity 2026.2.305, 2026-12.
- **Source:** Toolkit practice; see sapphire-firmware-build.
