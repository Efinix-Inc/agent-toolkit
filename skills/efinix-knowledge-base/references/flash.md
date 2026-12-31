# Knowledge base: FLASH

Entries use the format in `../SKILL.md`. IDs are `KB-FLASH-nnn`; next free number: 006.

### KB-FLASH-001: JTAG Bridge reports `Unsupported JTAG Bridge version: 0.0`
- **Symptom:** `Unsupported JTAG Bridge version: 0.0. Please choose the latest bundled JTAG Bridge image and then try again., aborting flash programming`.
- **Applies to:** JTAG Bridge flashing on Titanium and Topaz devices, Efinity 2026.1.
- **Cause:** The flash loader `.bit` is for a different die than the one on the board, so no bridge answers.
- **Solution:** Use the loader named after the device's JTAG IDCODE: `<efinity>/pgm/fli/<family>/u<IDCODE>.bit` (IDCODEs are in `<efinity>/pgm/bin/device_db.xml`; Ti375 is `u006A0A79.bit`). `flash.py` picks it automatically; pass `--loader <file>` to force one. Trying loaders blindly costs about a minute each.
- **Fixed in:** n/a (expected: each die needs its own loader).
- **Verified:** Ti375C529 Development Kit, Efinity 2026.1, 2026-12 (wrong loaders gave this message; `u006A0A79.bit` flashed and booted).
- **Source:** Efinity help installed with the software, Program using a JTAG Bridge; [AN 048](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=AN048) (JTAG IDs).

### KB-FLASH-002: Image merger prints `Unexpected error ... NoneType`
- **Symptom:** Efinity's combine/merge step prints `Unexpected error` mentioning `NoneType` but still writes the output file.
- **Applies to:** Efinity's image merger called directly.
- **Cause:** Not determined; the output is not affected.
- **Solution:** Check the output file (size, read-back), not the message. `flash.py` builds and verifies the combined image itself, so it is not affected.
- **Fixed in:** open.
- **Verified:** As recorded in efinity-flash (Ti60F225 Development Kit flow); not re-checked in 2026-12.
- **Source:** Toolkit practice (not from an Efinix user guide); see efinity-flash.

### KB-FLASH-003: `UART BLOCKED` after flashing or rebooting
- **Symptom:** `UART BLOCKED: COM8 held by another program ... Boot NOT verified.` (exit code 2).
- **Applies to:** Any board; Windows and Linux.
- **Cause:** Another program holds the board's serial port: a `uart.py` capture, a terminal (PuTTY, Tera Term, screen) or an IDE serial monitor.
- **Solution:** Close that program and run `flash.cmd <project> <app> --reboot` to re-check the boot. Do not flash again: the flash itself succeeded.
- **Fixed in:** n/a (expected behaviour).
- **Verified:** Ti375C529 Development Kit, 2026-12.
- **Source:** Toolkit practice (not from an Efinix user guide); see efinity-flash.

### KB-FLASH-004: `Cannot get SPI url` or `cannot access local variable 'spi'` when erasing or flashing
- **Symptom:** SPI Active stops with `Cannot get SPI url. Please check your board profile configuration.` (2026.1) or `cannot access local variable 'spi' where it is not associated with a value` (2026.2).
- **Applies to:** Efinity 2026.1 and 2026.2, boards flashed through the FTDI SPI port (seen on a Ti60F225 kit).
- **Cause:** The board's SPI port (USB interface 0) could not be opened, usually because it has no usable driver. Both messages concern this port.
- **Solution:** Nothing was written. `flash.cmd` goes on over JTAG Bridge by itself; `--mode jtag_bridge` starts there. The libusbK driver for interface 0 is optional (efinity-install).
- **Fixed in:** n/a (driver setup on the PC).
- **Verified:** Ti60F225 kit, Efinity 2026.2.305, 2026-12: JTAG Bridge flash and boot message seen.
- **Source:** Toolkit practice (not from an Efinix user guide).

### KB-FLASH-005: Flash passes but the UART stays silent on a project with a prebuilt bootloader
- **Symptom:** `FLASH PASS`, then no byte on any UART port; `bootloaderConfig.h` and the flashed address agree.
- **Applies to:** Projects whose `settings.json` has `APP_OVERWRITE` (hard SoC) or `HexFile_PathEnable` (soft SoC) on, such as the TinyML projects on Ti375C529.
- **Cause:** The bitstream holds the prebuilt `bootloader.hex`, which reads the firmware from its own address (`0x600000` in the 32 MB Ti375 one). The generated `bootloaderConfig.h` is not used, and can say `0x400000`.
- **Solution:** Current `flash.py` reads the address from that `.hex` and prints it. With an older one pass `--fw-addr 0x600000`. That bootloader also copies 32 MB from flash before `main()`, so the first text comes only after tens of seconds: the boot check waits up to 90 s (`--boot-wait` changes it). Do not flash again because the first 10 s were silent.
- **Fixed in:** agent-toolkit tools since 2026-12-30.
- **Verified:** address read correctly from the 10 prebuilt bootloaders in the TinyML repo; Ti375C529 kit, 2026-12-16: silent at `0x400000`, runs at `0x600000`.
- **Source:** Toolkit practice (not from an Efinix user guide).
