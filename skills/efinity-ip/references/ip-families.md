# IP families: what else to check

Find the core's row. Names are the user guides listed in the Efinix [Support Center](https://www.efinixinc.com/support/) under IP Core User Guides, as of 2026-12. Use the guide version that matches the installed IP version (`ip.py show`). The "also check" items are engineering guidance, not quotes from the guides: the guide wins where they differ.

## Active cores
| Family | Cores (user guides) | Also check after a change |
|---|---|---|
| Memory | FIFO, Block RAM Wrapper | Depth and width change data and count ports. FWFT or standard mode changes read latency. Sync or async clocks change the clock and reset ports: run efinity-cdc. Compare block RAM use |
| AXI | AXI Interconnect, AXI4-Stream Switch, AXI Data FIFO | Data, ID and address widths must match on both sides. For address map changes run sapphire-memory-map |
| Bridges and adaptors | DMA Controller, APB3 to AXI4 Lite Converter, Data Pipeline, PMA 64B66B Gearbox, PCIe SGDMA | DMA: channel count, order and widths must match the firmware driver and its channel defines; interrupts must match the SoC. Replacing an AXI VDMA: use direct mode, one transfer per frame, started again from the completion interrupt. |
| Memory controllers | HyperRAM, DDR3 Soft, SDRAM, ASMI SPI Flash, JTAG to SPI Flash Bridge, SD Host, DDR Hard Memory Controller-Reset, Trion DDR Calibration and Debug | Clock frequency and phase (PLL), pins and I/O standard, device timing from the memory data sheet, SDC, calibration signals. Test memory on the board. To change the memory **type**, use efinity-external-memory |
| MIPI | CSI-2 RX/TX, DSI RX/TX and D-PHY RX/TX, each as Controller and Controller V2; 2.5G CSI-2 RX/TX, 2.5G DSI RX/TX | Lane count, data rate and byte clock must agree with the sensor or panel, the PLL and the Interface Designer block. Pixel format changes data width. Resolution can need a deeper pixel FIFO. V2 and 2.5G have their own guides: do not treat them as upgrades, and check device support |
| Ethernet | Triple Speed Ethernet MAC, 10G MAC, USXGMII Multirate | PHY interface, clocks per speed, pins, SDC, MAC address and driver settings in firmware |
| High-speed serial | 8b/10b PCS | Transceiver block settings, reference clock, data width |
| Foundation | PLL Dynamic Reconfiguration, Trion PLL Auto-Reset, PRBS | PLL settings in the Interface Designer, clocks in the SDC, reset order. PLL Dynamic Reconfiguration: only some devices (list in migrate-clocks) |
| Arithmetic | CORDIC, Divider_2, Floating-Point, Integer Square Root | Latency can change with the settings: realign valid signals and parallel data paths. Compare DSP use; check rounding in simulation |
| Serial | UART, I2C, JTAG | Clock frequency and baud or bus rate, pins and pull-ups. JTAG: a free User TAP (efinix-debug-profiles) |

## Names in `settings.json`
| `name` | Guide |
|---|---|
| `efx_fifo_top` | FIFO |
| `efx_dma` | DMA Controller |
| `efx_hyper_ram` | HyperRAM Controller |
| `efx_ddr3_soft_controller` | DDR3 Soft Controller |
| `efx_ddr_reset_controller` | DDR Hard Memory Controller-Reset |
| `efx_csi2_rx`, `efx_csi2_rx_top` | MIPI CSI-2 RX: confirm which variant with **Open Documentation** on the core |
| `efx_dsi_tx` | MIPI DSI TX: confirm the variant the same way |
| `efx_soc`, `efx_hard_soc` | Sapphire SoC: not this skill |

These are the cores in EVSoC and TinyML. Add a row when another one is confirmed.

## End of life: do not use in new designs
| Core | Move to |
|---|---|
| Divider | Divider_2 |
| DDR Hard Memory Controller-Calibration; -Calibration and Reset | Ask Efinix support; the active list has the -Reset core and Trion DDR Calibration and Debug |
| Ruby, Ruby Vision, Jade and Opal RISC-V SoCs | Sapphire SoC (migrate-softcore) |

The replacements are read from the active list, not from an Efinix migration guide: compare features before swapping.

## Source
IP Core User Guide list, Efinix Support Center, 2026-12. `settings.json` names from the EVSoC and TinyML repositories.
