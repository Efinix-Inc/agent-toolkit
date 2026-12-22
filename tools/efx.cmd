@echo off
rem Usage: efx.cmd <tool.py> [args]   Run any toolkit Python tool with Efinity's Python and environment.
rem Use it instead of composing "cmd /c setup.bat && %EFX_PY% ..." yourself (variables get lost there).
rem The arguments after <tool.py> are passed through unchanged (KEY=VALUE stays intact; %1..%9 would split at =).
setlocal
if "%~1"=="" (echo usage: efx.cmd ^<tool.py^> [args] & exit /b 2)
call "%~dp0env.cmd" || exit /b 1
rem setup.bat points QT_PLUGIN_PATH at the Efinity app's Qt; Python needs its own (same as Efinity's python3.bat).
set "QT_PLUGIN_PATH=%EFINITY_HOME%/python311"
set "T=%~1"
if not exist "%T%" set "T=%~dp0%~1"
set "ALL=%*"
rem Drop the first argument (the tool) from the full command line.
call set "REST=%%ALL:*%1=%%"
"%EFX_PY%" "%T%" %REST%
