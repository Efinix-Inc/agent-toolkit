---
name: efinity-sta-tcl
description: "Query timing in batch with Efinity's STA Tcl shell instead of the GUI. Use when the default report isn't enough: more paths, a specific from/to/through path, CDC, clocks, exceptions or constraint coverage."
---

# efinity-sta-tcl

Query timing in batch with Efinity's STA Tcl shell instead of the GUI, for detail the default report does not give.

## Steps
1. From the project folder after a build, write the commands into a Tcl file under `outflow/`. `-file <name>` is already relative to `outflow/`: give the bare name. A failed `report_timing` is not a Tcl error, so check the output for `Failed` or `no va`.
2. Run it: `efx_run.bat <project>.xml -f sta_tclsh -t outflow/<file>.tcl` (Linux: `efx_run`). On Windows put these lines in a small `.cmd` file under `.agent-cache\` and run that, because quoting fails in Git Bash when the path has a space: `call "<repo>\agent-toolkit\tools\env.cmd"`, `cd /d "<project>"`, `efx_run.bat ...`. Without `-t` it opens an interactive shell and waits, which blocks an agent. Read only summaries back.
3. Common commands:
   | Need | Command |
   |---|---|
   | Overview | `report_timing_summary -file <name>` (without `-file` it overwrites `<project>.timing.rpt`) |
   | Specific path | `report_timing -from <x> -to <y> -through <z> -setup` / `-hold` |
   | More paths | `-npaths <n> -nworst <n>`, `-detail summary` |
   | Between clocks | `report_timing -from_clock <c1> -to_clock <c2> -npaths <n>` (`-from [get_clocks ...]` fails) |
   | Clocks | `report_clocks` |
   | Clock-domain crossings | `report_cdc -details` |
   | Ignored exceptions | `report_exceptions -ignored` |
   | Bus skew | `report_bus_skew` |
   | Constraint coverage | `check_timing -verbose` |
4. Read `check_timing -verbose` for: `no_clock`, `unconstrained_internal_endpoints`, `no_input_delay`, `no_output_delay`, `multiple_clock`. Each is a constraint gap.

## Output
Short answer to the question asked, plus the command used so it can be re-run.

## Related
efinity-timing, efinity-sdc-lint, efinity-cdc.

## Source
[Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p58, p110-120.
