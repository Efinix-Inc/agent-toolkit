---
name: sapphire-hard-soc
description: "Configure and write firmware for the Titanium hard RISC-V SoC (efx_hard_soc, Ti375 family), and move soft-Sapphire, MicroBlaze or other soft-CPU designs onto it: firmware flash address and slow boot, APB/AXI slave mapping, interrupts, four-core startup, cache fences. Use when a project targets Ti375 or a design moves to the hard SoC."
---
Things that differ from the soft Sapphire SoC and each cost a build or a flash if found late. Read once, before the first SoC generation.

## Steps
1. **Flash layout.** The bootloader is part of the bitstream, so choose first:
   - **Keep the project's prebuilt bootloader** (`APP_OVERWRITE_PATH` in the SoC's `settings.json`): fastest. The 32 MB one reads the app at `0x600000`, whatever `bootloaderConfig.h` says, and copies 32 MB first, so the UART is silent for tens of seconds. `flash.py` handles both: pass no `--fw-addr`.
   - **Build your own** (shorter boot): use `0x500000`. A Ti375C529 bitstream can end past `0x400000` (`0x4E0E8F` for a TinyML design), so the stock `0x400000` overlaps it. Check that the bitstream size on the `COMBINE` line stays below your address. Set `USER_SOFTWARE_FLASH` in `bootloaderConfig.h`, build the bootloader, point `APP_OVERWRITE_PATH` at its `.hex`, regenerate the SoC, and set `bootloaderConfig.h` again (generation resets it).
2. **Bus mapping**, before generating (a slave added later means generating again). Check each name in the project's `soc.h` and top level:
   | Item | Soft Sapphire (EVSoC Ti60/Ti180) | Hard SoC (TinyML Ti375C529) |
   |---|---|---|
   | Custom registers on AXI | fabric AXI slave | none free: use an APB slave, with a small bridge if the block speaks AXI |
   | Camera/display registers | `IO_APB_SLAVE_0_INPUT` | `IO_APB_SLAVE_1_INPUT` |
   | DMA control | `IO_APB_SLAVE_1_INPUT` | `IO_APB_SLAVE_0_INPUT` |
   | DMA interrupt | user interrupt A | user interrupt E (A to C are UART, SPI, I2C) |
   | External memory | HyperRAM or DDR controller IP | LPDDR4 inside the SoC block |
   | Firmware folder | `embedded_sw/SapphireSoc` | `embedded_sw/efx_hard_soc` |
3. **Firmware**, every app:
   - `CFLAGS+=-DSMP` in the makefile: cores 1 to 3 wait in `start.S`, `main()` runs on core 0. Without it the UART text is repeated and interleaved.
   - `asm volatile("fence w,w" ::: "memory");` after the CPU writes a buffer and before a DMA reads it.
4. **SDC:** a copied Ti375 reference can lack `create_clock` for the CSI-2 byte clock (period in ns = 1000 / the CSI-2 IP's `HS_BYTECLK_MHZ`) and name clocks your design does not have. Run efinity-sdc-lint before the first build.

## Rules
- Do not edit the generated BSP or the SoC wrapper; change settings with `gen_soc.cmd <project-folder> --set KEY=VALUE`.
- Put the bitstream end, app address and bootloader choice in the final report.

## Related
migrate-softcore, sapphire-firmware-build, sapphire-memory-map, efinity-flash, efinity-build, efinix-knowledge-base (KB-FLASH-005, KB-SOC-003).

## Source
Toolkit practice on the Ti375C529 kit, Efinity 2026.1, 2026-12-15 and 16. Bus and interrupt mapping: TinyML `tinyml_vision/Ti375C529_multicore_demo`.
