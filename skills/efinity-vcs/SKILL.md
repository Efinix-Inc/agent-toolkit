---
name: efinity-vcs
description: "Keep an Efinity project clean in git: what to commit, readable diffs of project and peripheral XML, and upgrade-only changes. Use before any commit or after opening a project in a newer Efinity."
---

# efinity-vcs

Keep an Efinity project clean in git: what to commit, readable diffs of project and interface XML, and spotting upgrade-only changes.

## Commit / ignore
| Commit | Ignore |
|---|---|
| `<project>.xml`, `<project>.peri.xml`, SDC files, `ip/*/settings.json`, RTL, debug profile files if used | `outflow/`, `work_*/`, firmware `build/`, RISC-V IDE `.metadata/` and `ideconfig.properties` (machine-specific paths), `.agent-cache/`, `embedded_sw/*_bak/` (left by an SoC upgrade in 2026.2+), `run_sweep_*/`, `run_AOE*/`, `ip/*/ipm/`, `ip/*/*_tmpl.*`, `ip/*/settings.checksum` |

## Steps
1. Check `.gitignore` covers the Ignore column; add missing lines. If the repository already tracks some of those files (`git ls-files`), leave them tracked and tell the user.
2. Before a commit, show `git status` and flag generated files that are staged.
3. For `*.peri.xml` diffs, describe each change as `block.setting: old -> new` instead of raw XML.
4. After opening the project in a newer Efinity: project files are not backward compatible. Efinity 2026.2 also rewrites the XML with new spacing, so compare with `git diff -w`. If `<project>.xml` changed only in version fields and paths, revert it unless the user wants to upgrade.
   An SoC upgrade (`gen_soc.cmd --upgrade`) also changes `settings.json` (on Ti375 `SW_BOARD` turns from a name into a number), `ip/<soc>/` files and `embedded_sw/<soc>/`: commit those together, and only when the user wants the project moved to that Efinity.
5. Before moving the project to another path or PC, delete `.metadata/` and `ideconfig.properties` from the IDE workspace.

## Related
efinity-interface, efinity-project-map.

## Source
[Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p14, p270); [Efinity RISC-V IDE UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-EMBEDDED-IDE) (pages as of v1.0: p11, p24).
