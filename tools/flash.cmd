@echo off
rem Usage: flash.cmd <project-folder> <app> [options]; the options are explained at the top of flash.py
setlocal
if "%~2"=="" (
  echo usage: flash.cmd ^<project-folder^> ^<app^> [--expect TEXT] [--boot-wait SECONDS] [--reboot] [--no-flash]
  echo        [--mode auto^|active^|jtag_bridge] [--fw-addr ADDR] [--loader FILE] [--url URL] [--any-board] [--list-usb]
  exit /b 2
)
set "NO_IDE=1"
call "%~dp0env.cmd" || exit /b 1
"%EFX_PY%" "%~dp0flash.py" %*
