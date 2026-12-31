@echo off
rem Usage: build.cmd <project-folder> <app> [skip-ip] [skip-fpga] [map-only]
rem Any Efinity + Sapphire project (EVSoC, TinyML): Sapphire generation -> efx_run ->
rem timing check -> firmware make. Stops at the first failure. Logs go to <project>\outflow\.
rem map-only stops after synthesis and prints whether the block RAM fits. fpga.py runs and checks efx_run.
setlocal
if "%~2"=="" (echo usage: build.cmd ^<project-folder^> ^<app^> [skip-ip] [skip-fpga] [map-only] & exit /b 2)
set "PROJ=%~f1"
set "APP=%~2"
call "%~dp0env.cmd" || exit /b 1
for /f "tokens=1,* delims==" %%a in ('""%EFX_PY%" "%~dp0project.py" "%PROJ%""') do set "P_%%a=%%b"
if not defined P_NAME (echo FAIL: no Efinity project in %PROJ% & exit /b 2)
echo PROJECT %P_NAME% %P_DEVICE% SoC=%P_SOC%
rem <app> is a folder name (gpioDemo) or a path under standalone (gpio/gpioDemo); Efinity 2026.1+ groups the
rem example apps in category folders (standalone\gpio\gpioDemo), older BSPs keep them flat (standalone\uart).
set "APP=%APP:/=\%"
for %%a in ("%APP%") do set "APPNAME=%%~nxa"
set "APPDIR="
set "SOCDIR="
rem An SoC upgrade in Efinity 2026.2+ leaves the old firmware folder as <soc>_bak: hide it from the search.
for /d %%d in ("%PROJ%\embedded_sw\*") do call :FIND_APP "%%d"
if not defined APPDIR (echo FAIL: no app %APP% under %PROJ%\embedded_sw\*\software\standalone[\category] & exit /b 2)
set "LOG=%PROJ%\outflow"
if not exist "%LOG%" mkdir "%LOG%"
set "SKIPIP="
set "SKIPFPGA="
set "MAPONLY="
for %%a in (%3 %4 %5) do (
  if /i "%%~a"=="skip-ip" set "SKIPIP=1"
  if /i "%%~a"=="skip-fpga" set "SKIPFPGA=1"
  if /i "%%~a"=="map-only" set "MAPONLY=--map-only"
)

if not defined SKIPIP (
  "%EFX_PY%" "%~dp0gen_sapphire.py" "%PROJ%" > "%LOG%\sapphire_gen.log" 2>&1
  if errorlevel 1 (type "%LOG%\sapphire_gen.log" & echo FAIL: Sapphire generation & exit /b 1)
  echo SAPPHIRE PASS
)

if not defined SKIPFPGA (
  "%EFX_PY%" "%~dp0fpga.py" "%PROJ%" %MAPONLY%
  if errorlevel 1 exit /b 1
  if defined MAPONLY exit /b 0
  "%EFX_PY%" "%~dp0timing.py" "%PROJ%" %P_NAME% || exit /b 1
)

rem Only now: on a fresh clone the BSP folder does not exist until the SoC has been generated.
rem The BSP makefiles build BSP_PATH from BSP; set it from the generated bsp\efinix\<dir> when unset.
if not defined BSP for /d %%b in ("%SOCDIR%\bsp\efinix\*") do set "BSP=efinix/%%~nxb"
pushd "%APPDIR%"
rem "all" by name: in the TinyML makefiles it is not the first target, so plain make only creates build\.
make all > "%LOG%\firmware_%APPNAME%.log" 2>&1
set "RC=%errorlevel%"
popd
if not "%RC%"=="0" (powershell -NoProfile -Command "Get-Content '%LOG%\firmware_%APPNAME%.log' -Tail 30" & echo FAIL: firmware make & exit /b 1)
if not exist "%APPDIR%\build\%APPNAME%.bin" (echo FAIL: %APPNAME%.bin not produced & exit /b 1)
echo FIRMWARE PASS %APPDIR%\build\%APPNAME%.bin
echo BUILD PASS
exit /b 0

:FIND_APP
set "FW=%~1"
if /i "%FW:~-4%"=="_bak" exit /b 0
if exist "%~1\software\standalone\%APP%\makefile" set "APPDIR=%~1\software\standalone\%APP%"
for /d %%c in ("%~1\software\standalone\*") do (
  if exist "%%c\%APP%\makefile" set "APPDIR=%%c\%APP%"
)
if defined APPDIR if not defined SOCDIR set "SOCDIR=%~1"
exit /b 0
