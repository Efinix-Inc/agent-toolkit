# Knowledge base: SOC (Sapphire generation)

Entries use the format in `../SKILL.md`. IDs are `KB-SOC-nnn`; next free number: 004.

### KB-SOC-001: Reference design asks for an older Sapphire IP version
- **Symptom:** SoC generation stops with an `AssertionError`, or the toolkit prints `SAPPHIRE FAIL: settings.json asks for efx_soc 3.4.0; this Efinity has 4.0.x`.
- **Applies to:** any project saved by an older Efinity. Efinity 2026.2 ships `efx_soc` 4.0.x and `efx_hard_soc` 2.0.x (4.0.1 and 2.0.1 with patch 2026.2.305.1.7); 2026.1 projects ask for 3.4.x and 1.23.x.
- **Cause:** `ip/<soc>/settings.json` names an IP version that this Efinity no longer ships; the IP Manager can only generate the installed version.
- **Solution:** `agent-toolkit\tools\gen_soc.cmd <project-folder> --upgrade` upgrades the IP to the installed version (the same as Upgrade in the IP Manager), then rerun the build with `skip-ip`. On 2026.2 the upgrade renames `embedded_sw/<soc>` to `<soc>_bak`; the tool copies the project's own apps back into the new folder. Commit the changed `settings.json` only if the user wants the project moved to this Efinity.
- **Fixed in:** n/a (by design: projects pin their IP version).
- **Verified:** Ti375C529 Development Kit, `efx_hard_soc` 1.22.0 → 1.24.0, Efinity 2026.1, 2026-12; SoC generated and the board booted. Ti60F225 kit, `efx_soc` 3.4.0 → 4.0.0, Efinity 2026.2.305, 2026-12: apps restored, build and timing passed, boot message seen.
- **Source:** Toolkit practice (not from an Efinix user guide); IP Manager upgrade flow.

### KB-SOC-002: SoC generation fails with only `GENERIC_ERROR`
- **Symptom:** `SAPPHIRE FAIL ResultCode.GENERIC_ERROR`.
- **Applies to:** Any Efinity version with `gen_soc.cmd`.
- **Cause:** The IP Manager rejected a parameter value. Seen with `GPIO0Width=3`: only 1, 2, 4, 8, 16 and 32 are accepted.
- **Solution:** Read the last IP Manager message above the FAIL line, correct that value with `gen_soc.cmd <project-folder> --set KEY=VALUE`, and rerun. Round GPIO widths up.
- **Fixed in:** n/a (current toolkit versions reject a wrong GPIO width first).
- **Verified:** Ti60F225 project, Efinity 2026.2.305, 2026-12: width 3 failed, 4 passed.
- **Source:** Toolkit practice; see efinity-project-new.

### KB-SOC-003: Hard SoC: UART text repeated and interleaved (`DDDuuuaaalll`)
- **Symptom:** Every character appears several times, and the app misbehaves.
- **Applies to:** Hard RISC-V SoC (Ti375 family), apps ported from a one-core soft Sapphire.
- **Cause:** Without `-DSMP` all four cores run `main()` on one stack.
- **Solution:** Add `CFLAGS+=-DSMP` to the app's makefile: cores 1 to 3 then wait in `start.S`.
- **Fixed in:** n/a (expected behaviour).
- **Verified:** Ti375C529 kit, 2026-12-16.
- **Source:** Toolkit practice; see sapphire-hard-soc.
