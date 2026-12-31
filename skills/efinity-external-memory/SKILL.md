---
name: efinity-external-memory
description: "Change a design's external memory type or size: HyperRAM, SDRAM, DDR3, LPDDR3, LPDDR4/4x or on-chip RAM only. Covers feasibility, controller, PLL, pins, AXI bridge, reset, SoC settings and firmware addresses. Use when moving to a board with different memory, choosing a memory for a new board, replacing a Xilinx MIG or Intel EMIF, or deciding whether data fits in block RAM or must go off chip."
---

# efinity-external-memory

Replace the external memory of a design without breaking what sits on top of it. Facts per memory type (devices, AXI style, clocks, calibration) and the EVSoC examples to copy from are in [references/memory-types.md](references/memory-types.md).

**Only asking whether data fits in block RAM?** Go straight to "Does it fit in block RAM instead?" in section 2; the rest is about changing the memory chip.

To change parameters of the same controller, use efinity-ip. To convert vendor block RAM macros, use migrate-memory-dsp.

## 1. Is it possible? (stop here if not)
The memory is a chip soldered on the board, or built into the FPGA package. RTL cannot turn one type into another.

| Situation | Do |
|---|---|
| Same board, other memory type | Not possible unless that chip is also fitted. Offer on-chip RAM only, or another board |
| Same board, no external memory wanted | Lean SoC with `DDR=0` (efinity-project-new). The program and buffers must fit in block RAM |
| Another Efinix board | Start from a working project **for that board** and move your logic into it. Do not carry the old memory pins, PLL or SDC across |
| New custom board | Choose with step 2, then the user confirms pinout, voltage and termination with the hardware designer |

Then check that the FPGA **and package** support the type (reference table). LPDDR4/4x and Trion DDR need a hard block that not every package has.

## 2. Is it big and fast enough?
- **Size:** program + stack + heap + every buffer. A frame buffer is width x height x bytes per pixel.
- **Bandwidth needed:** add up every stream, reads and writes separately: width x height x bytes per pixel x frames per second. Add CPU traffic.
- **Raw bandwidth:** transfers per second x data pins / 8. Plan on well under 100% of it: refresh, turnaround and short bursts cost time.

Example: one 1920x1080 stream at 4 bytes and 60 fps needs 498 MB/s. HyperRAM x16 at 200 MHz gives 800 MB/s raw, so camera write plus display read (995 MB/s) does not fit; a smaller frame or lower rate does.

Show the user this sum before changing anything.

### Does it fit in block RAM instead?
Check this before writing RTL or starting a build:
```
python agent-toolkit/tools/bram.py <project-folder> <WIDTHxDEPTH> ... [--replaces <WIDTHxDEPTH>] [--free N]
```
It reads the free blocks from the last place report; without one, pass `--free` from the repo's README resource table.

| Result | Do |
|---|---|
| `FITS` | Use block RAM |
| `RISK` | Split the memory by hand into full-size banks (1024 x 10 on Titanium). Left to synthesis, a 10-bit x 6144 ROM took 10 blocks instead of 6 (seen on Ti60) |
| `TOO BIG` | Compare the options and give the reason for the choice: compress it (fewer colours, run-length coding), put a small ROM in logic, free blocks that are not needed, or use external memory |

- A ROM in logic (`syn_romstyle = "logic"`) is limited to 10,240 bits per array by default, unused words included; above that synthesis stops with `EFX-0672`. The synthesis option `--max-bit-blast-mem-size` (0 to 99999) changes the limit; check the LUT count after raising it.
- After synthesis only (`--flow map`, as in efinity-sim), `bram.py <project-folder> --map` compares the real count with the device, before place and route.

## 3. Record the old design
Controller and settings (`ip.py <project-folder> show <ip>`, or the DDR block in `.peri.xml`), AXI width, ID width and style, clocks, reset and calibration signals, buffer addresses in the firmware, bandwidth of each master. Build it once and keep the timing and resource numbers.

## 4. Change it, in this order
1. **Interface Designer** (efinity-interface): remove the old memory pins, PLL outputs or DDR block, then add the new ones from the target board's `.isf` or working project.
2. **Controller:** soft controllers (HyperRAM, DDR3, SDRAM) are IP: add with efinity-ip. Hard DDR controllers are Interface Designer blocks, not IP; they also need their configuration or reset sequence.
3. **AXI:** keep the masters unchanged and adapt at the memory boundary. Match these four, in order:
   - half-duplex (one shared address channel, `arw`) or full-duplex (separate `aw` and `ar`);
   - data width; ID width; longest burst and outstanding reads the controller accepts.
4. **Sharing:** if the old memory had two AXI ports (CPU and DMA) and the new one has one, add an AXI interconnect. With two ports, use both.
5. **Reset:** hold the SoC and DMA in reset until the PLL is locked **and** calibration or configuration has passed. Add a timeout so a memory failure does not also lock out the JTAG debugger.
6. **SoC** (soft Sapphire): set `DDRWidth` and `DDR_AXI4` (0 = half-duplex, 1 = full-duplex) with `gen_soc.cmd <project-folder> --set ...`. On Ti375 the hard SoC includes its LPDDR4 settings: the user changes them in the IP Manager.
7. **SDC** (efinity-sdc-write): replace the memory clocks, I/O delays and clock groups; check new clock crossings with efinity-cdc.
8. **Firmware:** move every buffer address inside the new chip, and check the linker region and DMA addresses (sapphire-memory-map).

## 5. Verify, one layer at a time
1. Simulate with the controller's generated testbench.
2. On the board, check PLL lock and calibration first: an LED, or efinix-debug-profiles and efinix-debug-manual for a Virtual I/O probe.
3. Run a memory test from on-chip RAM: data patterns, then a value equal to its own address across the **whole** chip. This finds wrong size and swapped address bits.
4. Then CPU boot, then DMA, then the full application. Repeat after a cold power-up, not only after JTAG loading.
5. Compare timing, resources and measured bandwidth with step 3.

## Traps
| Trap | Why |
|---|---|
| Buffers beyond the end of the chip | The SoC's `DDRSize` window is 3.5 GB in all EVSoC soft-SoC projects, whatever chip is fitted, so nothing reports an error; addresses can wrap and corrupt the program |
| Memory works after JTAG load but not after power-up | Reset released before calibration, or calibration needs a retry |
| Reads hang or return wrong data | Burst length, `RLAST` or outstanding reads beyond what the controller supports |
| Random single-bit errors | Read-clock phase, wrong I/O voltage or missing VREF: a hardware or PLL matter, not firmware |

## Rules
- Never guess pins, voltages, termination or memory timing. Take them from the board's working project, schematic or data sheet, or ask.
- Wrong I/O voltage can damage hardware: the user confirms bank voltages and jumpers before the first power-up.
- Change the memory only. Leave the application and its other clocks alone until the memory test passes.

## Output
Feasibility answer, bandwidth and size sum, a table of what changed (pins, PLL, controller, AXI, reset, SoC, SDC, firmware), then results of each verify step.

## Related
efinity-ip, efinity-interface, efinity-project-new, efinity-sdc-write, efinity-cdc, sapphire-memory-map, migrate-board, migrate-memory-dsp.

## Source
See the reference file. The procedure is engineering practice based on the EVSoC and TinyML reference designs; it has not been run end to end.
