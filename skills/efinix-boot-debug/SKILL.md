---
name: efinix-boot-debug
description: "Find out why a programmed FPGA doesn't run by checking UART, the configuration status register, programming options and firmware offset in order, and decode Programmer errors. Use when flashing succeeded but the board shows nothing or the wrong behaviour."
---

# efinix-boot-debug

Find out why a programmed FPGA does not run, by checking UART, configuration status, programming options and firmware offset in that order, and decode Programmer errors.

## Steps (stop when a step explains the fault)
1. **UART** (efinix-uart): any output at all after reset? 
   - Output but wrong -> firmware problem (sapphire-riscv-debug).
   - Nothing -> first rule out the capture: the right COM port, not held by another program, opened before the reset, and long enough (a bootloader that copies 32 MB stays silent for up to 90 s, sapphire-hard-soc). The board's USB name (`--list-usb`) must match the project's device. Still nothing -> do steps 3 and 4, which need no user, then step 2 if they do not explain it.
2. **Configuration status register**: ask the user to read the CSR in the Efinity Programmer and paste it. Check:
   | Bit / field | Meaning if wrong |
   |---|---|
   | `CDONE` = 0 | Configuration did not finish |
   | `IN_USER` = 0 | FPGA not in user mode |
   | `NSTATUS` = 0 | Bitstream for another configuration mode or width, a CRC error, or an encryption key mismatch |
   | `SYNC_PAT_FOUND` = 0 | Only meaningful while `CDONE` = 0: no start of bitstream seen, check board and power. After a successful configuration it returns to 0, so 0 on a running FPGA is normal |
   | `CRC32_ERROR_CORE` / `CRC32_ERROR_PERIPH` = 1 | Corrupt bitstream |
   | `CONFIG_END` = 0 | Configuration still running or never started |

   `USERCODE` is a separate JTAG register, not part of this one; it confirms which build is loaded.
3. **Options vs mode**: bitstream options (active/passive, width, 4-byte addressing, clock) must match the Programmer mode and board straps.
4. **Firmware offset**: firmware flashed at the address the SoC bootloader reads from: `USER_SOFTWARE_FLASH` in `embedded_sw/<soc>/software/standalone/bootloader/src/bootloaderConfig.h`, unless `settings.json` embeds a prebuilt bootloader (`APP_OVERWRITE_PATH` or `HexFile_Path`): then only that `.hex` counts, and the header can show a different address. The address differs between projects, even on one device: do not reuse one from another project. `flash.py` finds it and prints which address it used. Image size fits in the erased range.
5. **Programmer errors**: look up the exact message in the Programmer message table of the [Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) and give its fix.

## Output
Which step failed, the evidence and the fix.

## Related
efinity-flash, efinix-uart, efinix-board, sapphire-memory-map, efinix-knowledge-base (look the error or question up there first).

## Source
[Efinity Software UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=UG-EFN-SOFTWARE) (pages as of v19.0: p159-180).
