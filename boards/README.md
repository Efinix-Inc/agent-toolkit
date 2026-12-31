# Development kit and daughter card pin maps

Two CSVs per Efinix development kit and board revision: what each FPGA ball connects to on the board
(`<kit>-rev<x>.csv`), and what each of those parts is (`<kit>-rev<x>-parts.csv`).
They come from the boards' CAD netlists, so they show every connection, including nets that have no
name on the schematic and signals that pass through a series resistor. Agents read them in place of
the schematic PDF when they need to know which ball drives an LED, a button, the UART, a clock,
a connector pin or the memory. Skill: `efinix-board-pins`.
The cards that plug into the kits have their own maps in `cards/`: see [Adapter and daughter cards](#adapter-and-daughter-cards).

| Pin map | Kit | Board revision |
|---|---|---|
| `ti125f225-revb1.csv` | Ti125F225 Development Kit | Rev B1 |
| `ti180j484-reva1.csv` | Ti180J484 Development Kit | Rev A1 |
| `ti375c529-revb.csv` | Ti375C529 Development Kit | Rev B (Rev A boards differ on 12 FMC nets: see the file) |
| `ti375n1156-revb.csv` | Ti375N1156 Development Kit | Rev B |
| `t120f324-rev2.1.csv` | Trion T120 BGA324 Development Kit | Rev 2.1 |
| `t120f576-revb1.csv` | Trion T120 BGA576 Development Kit | Rev B1 |

Not here yet: Ti60F225, Ti180M484 and the other kits. For those, use the kit's schematic.

Each pin map has a parts file next to it with the same name plus `-parts`.

## Pin map format

Each file starts with `#` comment lines: the board, the pinout file the pin
names come from, the checks that were run, and notes on revisions and DDR bit swaps. Then the columns:

| Column | Meaning |
|---|---|
| `ball` | Package ball, for example `E9` |
| `pin_name` | FPGA pin name from the latest Efinix pinout file, for example `GPIOR_165_PLLIN1` |
| `bank` | I/O bank |
| `net` | Board net. Names like `N13961382` are nets without a name on the schematic; `(not connected)` means no board connection |
| `connects_to` | Other parts on the net as `REF.PIN (part)`, or `REF.PIN=PIN_NAME (part)` where the netlist names the pin (`U26.6=SCLK`, `SD1.3=CMD`). A series resistor or bead is followed once: `R318 33R -> U57.33 (FT4232H-56Q-REEL) [UART_TXD]`. An LED driver is followed through the transistor: `Q2 switches LED2.1=CATHODE (LED green)`. A pull-up or pull-down shows as `R251 10K to 1V8`. Power and ground nets show only a count |

Look up a function with a text search, for example `grep -i uart boards/ti375c529-revb.csv`.

Pin names of the other parts are only in the files made from schematic netlists: Ti125F225 and
Ti180J484. The Ti375 and T120 files come from board netlists, which number the pins but do not name
them; use the parts file and the part's datasheet or the kit user guide for those.

## Parts file format

Every part wired to the FPGA directly, through one series resistor or bead, or through an LED-driver
transistor. Passive parts, test points and the FPGA itself are left out.

| Column | Meaning |
|---|---|
| `ref` | Reference designator, as in the pin map and on the board, for example `J13` |
| `part` | Part number or value from the netlist |
| `kind` | What the part is: from the part number for common part families (memory, flash, PHY, FTDI bridge, connectors, oscillators), or for headers from the nets on them (PMOD, JTAG, bank voltage jumper). Blank when neither says. A guide, not a datasheet: check the kit user guide before relying on it |
| `fpga_nets` | How many FPGA nets reach the part |
| `nets` | Up to six of those nets' names |

For example `J13,2X6_2_54MM_PIN_SOCKET,PMOD connector A,8,PMOD_A_IO_0 ...` on the Ti375C529.

## Adapter and daughter cards

One CSV per card and revision in `boards/cards/`: what each connector pin on the card connects to.

| Card map | Card | Card revision |
|---|---|---|
| `cards/fmc-qse-revd.csv` | FMC-to-QSE Adapter Card (EFX_GPIO_FL_DC_D) | Rev D |
| `cards/fmc-qse-revc.csv` | FMC-to-QSE Adapter Card (EFX_GPIO_FL_DC_C) | Rev C |
| `cards/hdmi-rev1.0.csv` | HDMI Connector Daughter Card (EFX_HDMI) | Rev 1.0 |
| `cards/dual-picam-rev2.1.csv` | Dual Raspberry Pi Camera Connector Daughter Card (EFINIX_IFB_PICAMX2) | Rev 2.1 |
| `cards/mipi-lvds-rev1.0.csv` | MIPI and LVDS Expansion Daughter Card (EFX_DC_GPIO_B) | Rev 1.0 |

The two adapter revisions differ on 8 signals: J2 pins 32 and 34, and J3 pins 32, 34, 37, 38, 39 and 40.
For cards that are not listed, use the card's schematic.

| Column | Meaning |
|---|---|
| `connector` | Connector on the card, for example `J1`. The `# Parts:` line at the top says what each one is |
| `pin` | Pin number without leading zeros. Some kit pin maps write `P1.02` for the same pin 2 |
| `net` | Net on the card; `(not connected)` means the pin is unused |
| `connects_to` | Other pins on the net as `REF.PIN`, or `REF.PIN=PIN_NAME` for a chip. `R4 2K to 1V8` is a pull-up. Power and ground nets show only a count |

To follow a signal from the FPGA to a card, match connector pins:

1. Card plugged into a QSE socket on the kit: the socket's pin n is the card plug's pin n. On the Ti125F225, `QSE1.31` in the
   kit's pin map meets `J1,31` in `hdmi-rev1.0.csv`, which is `HDMI_D0`.
2. Card plugged into the FMC adapter: the kit's FMC pin (`J5.C18` on the Ti180J484) is the adapter's `J4,C18`. That row gives the
   adapter socket and pin (`J1.13`), which is the card plug's pin 13 (`HDMI_D6` on the HDMI card).

## Checks

Every kit file was checked before release:
- against the public schematic PDF: every named net on an FPGA ball appears in it, except 12 Ti375C529 FMC
  nets that Rev B renamed (the public schematic is still Rev A2);
- against the kit's reference designs where the toolkit could read them (EVSoC, TinyML and a Ti375C529
  test design): every pin they use lands on the expected net;
- pin names against Efinity 2026.1's package database: all agree (four Ti375N1156 supply balls have another name);
- part kinds against the kit user guides for a sample of connectors (PMOD, FMC, Raspberry Pi header and bank
  voltage selectors on the Ti375, Ti180 and T120 kits).

Every card file was checked too:
- every connector pin against the pin tables in the card's user guide. They agree, except FMC pin D32 on the adapter: the netlist and
  both schematics have it on 3V3, the user guide says GND;
- the adapter's two revisions against their public schematics (FMC-QSE-C-DC-SCHM and FMC-QSE-D-DC-SCHM);
- from the FPGA pin to the card, against working designs: all 22 HDMI signals of the EVSoC Ti125F225 design, the EVSoC Ti180J484 design
  (through the FMC adapter's J1) and the TinyML Ti375C529 design, and the camera signals of the same Ti125F225 and Ti375C529 designs.
  No design used the MIPI and LVDS card or the adapter's J2 and J3.

The files are generated from the netlists and are not edited by hand. If a row is wrong, report it on the
[agent-toolkit issue tracker](https://github.com/Efinix-Inc/agent-toolkit/issues) with the kit, its board
revision (printed on the board) and the ball.
