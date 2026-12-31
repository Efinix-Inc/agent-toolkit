---
name: efinix-board-pins
description: "Look up what each FPGA ball connects to on an Efinix development kit (LEDs, buttons, UART, clocks, connector pins, memory, flash) what each connected part is, and which FPGA ball reaches a pin on an adapter or daughter card (FMC-to-QSE, HDMI, dual Raspberry Pi camera, MIPI/LVDS), from the toolkit's pin maps. Use when assigning or checking pins for a dev kit or its cards, or porting a design to one."
---

# efinix-board-pins

Find which FPGA ball drives what on an Efinix development kit, from the pin maps in `agent-toolkit/boards/`, and check a design's pins against the board. Each kit has a pin map (`<kit>-rev<x>.csv`, ball by ball) and a parts file (`<kit>-rev<x>-parts.csv`, what each connected part is). The cards that plug into the kits have maps in `boards/cards/`, one row per connector pin.

## Steps
1. **Find the kit and its board revision.** The device and package are in the project `.xml` (`<efx:device_info>`). The revision is printed on the board: ask the user if it matters and nobody has said. Open the matching file in `agent-toolkit/boards/` (list in `boards/README.md`). If the revision differs from the file's, read the file's notes: they say what changed between revisions, when known.
2. **Read the notes at the top of the file** (`#` lines): revision differences, shared balls, DDR bit swaps.
3. **Find the part first when you know the function but not the reference**: search the parts file (`grep -i -E "pmod|fmc|ethernet|flash|ftdi" agent-toolkit/boards/<kit>-rev<x>-parts.csv`) to get the reference (`J13`, `U50`), then search the pin map for it (`grep "J13\." ...`).
4. **Look up a function by text search** instead of reading the whole file: `grep -i -E "uart|led|sw|osc|clk" agent-toolkit/boards/<file>.csv`. Search the `net` and `connects_to` columns for the board side (net names, connector pins such as `J17.H38`, part numbers such as `FT4232H`), and `pin_name` for the FPGA side (`GPIOR_165`).
5. **Follow unnamed nets through `connects_to`.** A net like `N13961382` has no schematic name; the part on the other side tells you what it is (`R318 33R -> U57.33 (FT4232H-56Q-REEL) [UART_TXD]` is the UART TX through a 33 Ω resistor). Where the netlist names the far pin it is shown after `=` (`U26.6=SCLK`); on the Ti375 and T120 files it is not, so take the pin's function from the part's datasheet or the kit user guide.
6. **Check a design's pins** (porting, or before a build): for each pin in the `.peri.xml` (`gpio_def`, `lvds_def` and similar), find the row whose `pin_name` is that name or starts with it plus `_` (`GPIOL_08` matches `GPIOL_08_CDI0`). Report every pin whose net does not fit the signal (a camera reset on an LED net, a UART on a DDR ball), and its bank, so bank voltage and I/O standard can be checked (efinity-interface).
7. **For a signal on a plug-in card**, join the maps by connector pin instead of guessing from net names:
   - Ask which socket the card is in, if the design's README does not say. The files are listed in `boards/README.md`.
   - Card on a kit QSE socket: socket pin n is the card plug's pin n. Card function to FPGA ball: `grep "HSYNC" agent-toolkit/boards/cards/hdmi-rev1.0.csv` gives `J1,37`; then `grep -E "P1\.0?37\b"` in the kit's pin map gives the ball.
   - Card on the FMC-to-QSE adapter: find the adapter socket pin in `agent-toolkit/boards/cards/fmc-qse-rev<x>.csv` (`J1,37` gives `J4.H4`), then search the kit's pin map for that pin on its FMC connector (`J5.H4` on the Ti180J484).
   - Adapter Rev C and Rev D differ on J2 pins 32, 34 and J3 pins 32, 34, 37 to 40: ask which revision the user has before using those pins.
   - Ti375C529 sockets P1 and P2: pins 32, 34 and 37 to 40 go through level shifters. The note at the top of its pin map says which net is which pin.
8. **For DDR**, use the file's DDR note: if the board swaps data bits, the DDR block's pin swap in the `.peri.xml` (`<efxpt:pin_swap>`) must match. Copy it from the kit's reference design; do not work it out by hand.

## Rules
- The parts file's `kind` comes from the part number or the nets on a header, not from a datasheet: confirm it in the kit user guide before telling the user what a connector is for.
- A pin map answers "what is this ball wired to". Jumper positions, default settings and the meaning of a connector are in the kit user guide (efinix-docs): use both.
- No file for a card: say so and use the card's schematic or user guide. Do not assume another card has the same pinout.
- No file for the kit or revision: say so and use the kit's schematic PDF (`https://www.efinixinc.com/support/docsdl.php?s=ef&pn=<KIT>-BRD-SCHM`). Never take pins from another kit's file.
- Pin names follow the latest Efinix pinout file. If an older design or schematic uses a longer or shorter name for the same ball (for example an extra `_CDO31`), it is the same pin.
- Never edit the files. If a row looks wrong, tell the user what you found and point to the agent-toolkit issue tracker (`boards/README.md`).

## Output
Each signal asked about: ball, pin name, bank, net and what it connects to; for a card signal, also the kit connector pin and the card connector pin. For a design check: pins checked, pins that look wrong, and the file and revision used.

## Related
efinity-interface, migrate-board, migrate-io, efinix-board, efinix-docs.

## Source
Generated from the development kits' and cards' board netlists, checked against the public schematics and the kits' reference designs; pin names from the Efinix pinout files ([Ti375 pinout](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=TI375-PINOUT), [Ti180](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=TI180-PINOUT), [Ti125](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=TI125-PINOUT), [T120](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=T120-PINOUT)). Details in `boards/README.md`.
