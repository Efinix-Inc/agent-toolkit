# External memory types on Efinix FPGAs

Check the current user guide and the FPGA's data sheet before relying on a row: support changes with device, package and speed grade.

## Types
| Memory | Controller | FPGAs | AXI side | Clocks and calibration |
|---|---|---|---|---|
| HyperRAM | Soft IP `efx_hyper_ram` | Titanium, Topaz | AXI3 **half-duplex**, or native. 32 to 256 bit | RAM clock, 90 degree clock, and a calibration clock with dynamic phase. PLL auto-calibration recommended. Up to 200 MHz; 250 MHz only on Ti35 and Ti60 F100S3F2 (not the L parts) and Ti125 M225S4F4, which have the HyperRAM built in |
| SDRAM | Soft IP (SDRAM Controller) | Trion only | AXI4 or native (Efinix recommends native for performance) | CAS latency 2 or 3, half or full rate |
| DDR3 / DDR3L | Soft IP `efx_ddr3_soft_controller` | Titanium, Topaz (not Trion) | AXI4 or native. EVSoC instantiates it with one **shared** address channel and a read/write flag | Five clocks at 400 MHz DDR: controller, core, DQS, write (90 degree), read (dynamic phase). `cal_ena`, `cal_done`, `cal_pass`. Up to 800 MT/s. Needs VREF at half VDD |
| LPDDR2, LPDDR3, DDR3, DDR3L | **Hard block**, Trion | Only Trion packages with a DDR block | Two targets, **half-duplex** (shared address): 128 and 256 bit in EVSoC | Own DDR PLL; a reset sequencer (`efx_ddr_reset_controller` IP) starts it |
| LPDDR4, LPDDR4x | **Hard block**, Titanium and Topaz (Topaz: LPDDR4 only) | Ti85, Ti90, Ti120, Ti135, Ti165, Ti180, Ti240, Ti375; Tz75, Tz100, Tz110, Tz170, Tz200, Tz325. Not every package; x16 or x32 depends on the package | Two **full-duplex** AXI4 ports, 512 bit in EVSoC | Own DDR PLL; `CFG_START` / `CFG_DONE` configuration sequence |

## Working examples to copy from
| Project | Memory | SoC `DDR_AXI4` / `DDRWidth` | How CPU and DMA share it |
|---|---|---|---|
| EVSoC `T120F324_*`, `T120F576_*` | Hard DDR block; type is in `.peri.xml` (`cs_mem_type`) | 0 / 128 | CPU on target A (128 bit), DMA on target B (256 bit) |
| EVSoC `Ti60F225_dsi` | HyperRAM x16, 200 MHz | 0 / 128 | One port through `axi_interconnect` |
| EVSoC `Ti125F225_hdmi` | DDR3L, soft controller | 1 / 128 | One port through `axi_full_to_half_duplex`; `MAX_OUTSTANDING_RD` must stay 1 (controller `RLAST` issue noted in the RTL) |
| EVSoC `Ti180J484_hdmi` | LPDDR4x, hard block | 1 / 512 | CPU on AXI0, DMA on AXI1 |
| TinyML `Ti375C529_*` | LPDDR4x, hard block with the hard SoC | set inside the hard SoC IP | Hard SoC memory port |

`Ti125F225_hdmi/edge_vision_soc.v` also shows a calibration retry and a SoC reset timeout worth reusing.

## Firmware buffer addresses in EVSoC (`board_config.h`)
| Buffer | T120, Ti125, Ti180 | Ti60 (HyperRAM) |
|---|---|---|
| Camera | `0x01000000` | `0x00100000` |
| Grayscale | `0x02000000` | `0x00500000` |
| Sobel | `0x03000000` | `0x00900000` |

`0x03000000` is 48 MB into the memory: too high for a 32 MB (256 Mbit) HyperRAM, so the Ti60 project uses lower addresses.

## Source
Efinix user guides: [HyperRAM Controller](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=HYPERRAM-CORE), [DDR3 Soft Controller](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-CORE-DDR3-CONTROLLER), [SDRAM Controller](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=SDRAM-CORE), [Trion DDR DRAM Block](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-DDR-DRAM), [Titanium DDR DRAM Block](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=DDR-DRAM-TI), [Topaz DDR DRAM Block](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=DDR-DRAM-TZ), Supported IP by family (`<efinity>/doc/topics/ipmgr-supported-ip-byfamily.html`). Project values read from the EVSoC and TinyML repositories, 2026-12.
