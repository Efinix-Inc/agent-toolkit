---
name: efinity-lock-placement
description: "Lock the placement and routing of a small critical block so it stays fixed while the rest of the design changes (beta). Use for logic with strict routing needs, such as delay lines."
---

# efinity-lock-placement

Lock the placement and routing of a small critical block so it stays fixed while the rest of the design changes (beta feature). For logic with strict routing needs such as delay lines.

## Steps
1. Close timing on the block first.
2. Dump templates: in `efx_pnr_settings.ini` in the project folder put `dump_placeloc = on` and `generate_rcf_template = on` (Trion: also `route_dump_constraint_file = on`), one per line, and rebuild. This writes `outflow/<project>.out.placeloc` and `<project>.rcf.template`.
3. Copy only the block's entries into your own `my.placeloc` and `my.rcf` in the project folder, not `outflow/`.
4. In the same `.ini` replace the dump lines with `loc_assignment = my.placeloc` and `rcf_file = my.rcf` (Trion: `routing_constraint_file = my.route2`). The guide also uses `placer_keepout_file = my.placer_keepout`.
5. Recompile without other changes and confirm the block is placed identically.

## Rules
- `efx_pnr_settings.ini` also affects option sweeps: remove or rename it before one.
- Lock as little as possible; locks reduce the placer's freedom for everything else.
- Re-dump after any change to the block itself.

## Related
efinity-timing, efinity-project-settings.

## Source
[Efinity Timing Closure UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TIMING) p80-89.
