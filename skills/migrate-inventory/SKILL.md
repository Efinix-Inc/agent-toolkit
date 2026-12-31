---
name: migrate-inventory
description: "Scan a Xilinx, Intel or Lattice project and list every vendor-specific part to port, with an effort estimate and a fitting Efinix device. Use at the start of any port to Efinix."
---

# migrate-inventory

Scan a Xilinx, Intel or Lattice project and list every vendor-specific part to port, with an effort estimate and a fitting Efinix device. First step of any port.

## Steps
1. Identify the source tool from its files:
   | Vendor | Files |
   |---|---|
   | Xilinx Vivado | `.xpr`, `.xci`, `.xdc` |
   | Intel Quartus | `.qsf`, `.qip`, `.sdc` |
   | Lattice | `.lpf` in the sources (Efinity writes its own `.lpf` into `outflow/`: ignore it) |
2. Search the RTL for vendor primitives: `IBUF`, `OBUF`, `IOBUF`, `BUFG`, `MMCM*`, `PLL*`, `IDDR`, `ODDR`, `RAMB*`, `DSP48*`, `altsyncram`, `altpll`, `iopll`, other `alt*` / `unisim` cells.
3. List IP cores (`.xci`, `.qip`), constraint files, and vendor attributes in RTL.
4. Get source resource use (LUT, FF, BRAM, DSP, I/O) from the vendor's last report if present; pick Efinix devices with enough margin (about 20%).
5. **Before filling the `Efinix target` column, open the owner skill of every category you found** (its `SKILL.md`, not from memory):
   | Found | Open |
   |---|---|
   | Vendor IP core (`.xci`, `.qip`) | migrate-ip, then the IP list in `efinity-ip/references/ip-families.md` |
   | Block RAM, ROM, DSP | migrate-memory-dsp |
   | External memory controller (MIG, EMIF) | efinity-external-memory |
   | PLL, MMCM, clock buffer, clock changed at runtime | migrate-clocks |
   | I/O primitive, tri-state | migrate-io |
   | `.xdc`, `.qsf`, `.lpf` | migrate-constraints |
   | Vendor attribute in RTL | migrate-attributes |
   | MicroBlaze, Nios | migrate-softcore |
6. If the port goes into an existing Efinix design, compare the block RAM, logic and DSP needed with what that design leaves free, before choosing where data is stored or starting a build.
7. Estimate effort per item: Low (rename / attribute), Medium (rewrite to inferable RTL or Interface Designer), High (IP with no Efinix equivalent).

## Output
Table: item, file:line, category (I/O, clock, memory, DSP, IP, constraint, attribute, soft CPU), Efinix target, effort, owner skill (migrate-*). Then totals and the suggested device.

## Rules
- Write `no Efinix IP` only after checking the IP list in step 5 and the installed IP Catalog. Otherwise write `to confirm`.
- In the owner skill column, list only skills you opened.
- Exact primitive and interface mappings need the Efinix Titanium [Primitives](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TIPRIM) and [Interfaces](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TiINTF) UGs (also installed as `<efinity>/doc/pdf/efinity-quantum-ti-primitives-ug.pdf`): if they are not available, mark the mapping `to confirm` instead of guessing.

## Related
The owner skills in step 5; next is migrate-rtl-check.

## Source
Intel AN 307 (vendor port structure); Efinix Titanium [Primitives](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TIPRIM) and [Interfaces](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-TiINTF) UGs (needed for exact mappings).
