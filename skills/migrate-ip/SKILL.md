---
name: migrate-ip
description: "Map each vendor IP core to an Efinix IP Manager core, or flag it as missing. Use when a ported design uses vendor IP."
---

# migrate-ip

Map each vendor IP core to an Efinix IP Manager core, or flag it as missing.

## Steps
1. List IP cores from `.xci` / `.qip` / RTL instances, with their key parameters.
2. For each, find the Efinix IP Manager equivalent (FIFO, AXI interconnect, DDR controller, MIPI, Ethernet, PCIe, arithmetic and others): look it up in `efinity-ip/references/ip-families.md`, then confirm it in the IP Catalog of the installed Efinity version.
3. Compare interfaces (port names, widths, protocol, latency) and list differences that need glue logic.
4. Add and generate the Efinix IP with efinity-ip.

## Output
Table: vendor IP, parameters, Efinix IP or `MISSING`, interface differences, effort.

## Rules
- Never invent a replacement for a missing IP: flag it and let the user decide (buy, write, or drop).

## Related
migrate-inventory, efinity-ip, efinity-build.

## Source
Intel AN 307 (vendor port structure); Efinix Titanium [Primitives](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TIPRIM) and [Interfaces](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TiINTF) UGs (needed for exact mappings); [Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p59-68).
