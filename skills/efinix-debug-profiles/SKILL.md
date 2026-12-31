---
name: efinix-debug-profiles
description: "Plan JTAG User TAPs and use several debug profiles in one design: manual plus wizard, or one profile per team member. Use when choosing USER1 or USER2 for a debug core, when a Sapphire SoC already uses a TAP, or when combining debug flows."
---

# efinix-debug-profiles

Give every debug profile its own JTAG User TAP, and switch between profiles without rebuilding.

## 1. Find a free TAP
List the TAPs in use: `grep -n "jtag_def" <project>/*.peri.xml`. The Debugger guides cover only `JTAG_USER1` and `JTAG_USER2`, and each TAP serves one function.

| In the project | Use for debug cores |
|---|---|
| No JTAG block | USER1, then USER2 |
| Sapphire SoC on USER1 (EVSoC and TinyML on Trion, Ti60, Ti125, Ti180) | USER2 |
| Sapphire SoC on USER2 (TinyML on Ti375) | USER1 |
| Both used | None free: put the new probes into an existing manual profile |

The Efinix tutorial uses USER1, and `mark_debug` writes its choice as `jtag_user` in `outflow/debug_profile.mark_debug.json`: check it, because USER1 is wrong in most Sapphire projects. For an automatically inserted core, `python agent-toolkit/tools/fpga.py <project-folder> --check-only` reports a clash in seconds.

## 2. Combine profiles
| Combination | How |
|---|---|
| Manual + wizard | Do efinix-debug-manual up to its compile step, then efinix-debug-wizard with the other TAP and auto-instantiation **on**. Compile once |
| Two manual profiles (for example, one per person) | Do efinix-debug-manual once per profile: different profile name, `_top.v`, JTAG block and TAP. Compile once |
| VIO + Logic Analyzer beside a Sapphire SoC | Only one TAP is free: put both cores in **one** manual profile |

## 3. Switch profiles while debugging (user)
1. **Perspectives > Profile Editor > Import Profile**, then choose the `.json`: `<profile>.json` (manual) or `debug_profile.wizard.json` (wizard).
2. **Perspectives > Debug**, then set **User TAP** to that profile's TAP.
3. Connect, debug (efinix-debug-capture), and disconnect before the next profile.

To use both at once (Efinity 2025.2+), open one Debugger window per TAP with **Tools > Open Debugger** and turn on **Shared** in each. Shared mode does not support SPI Active programming, Trion T4, T8 and T13, or some T20 packages: check the Concurrent Debugging page for a T20. With RISC-V firmware debugging as well, follow sapphire-co-debug.

## Output
Keep this table in the reply, so profile, TAP and bitstream stay matched:

| Profile `.json` | Cores | JTAG block | TAP |
|---|---|---|---|

## Rules
- Commit each `<profile>.json` with its `<profile>_top.v`: they share a UUID.

## Related
efinix-debug-wizard, efinix-debug-manual, efinix-debug-core, efinix-debug-capture, sapphire-co-debug.

## Source
[Efinity Debugger Tutorial](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-TUTORIALDBG) (pages as of v2.1: p10-14); Efinity help installed with the software, Concurrent Debugging (`<efinity>/doc/topics/dbg-co-debug.html`) and Debug Wizard (`<efinity>/doc/topics/dbg-wizard.html`). SoC TAP use read from the `.peri.xml` files of EVSoC and TinyML, 2026-12.
