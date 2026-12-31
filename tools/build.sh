#!/usr/bin/env bash
# Usage: build.sh <project-folder> <app> [skip-ip] [skip-fpga] [map-only]   Linux counterpart of build.cmd.
# Any Efinity + Sapphire project: Sapphire generation -> efx_run -> timing check -> firmware make.
# map-only stops after synthesis and prints whether the block RAM fits. fpga.py runs and checks efx_run.
# Stops at the first failure. Logs go to <project>/outflow/. <app> is a folder under
# embedded_sw/<soc>/software/standalone/ (gpioDemo) or a path below it (gpio/gpioDemo).
if [ -z "${2:-}" ]; then echo "usage: build.sh <project-folder> <app> [skip-ip] [skip-fpga] [map-only]"; exit 2; fi
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(cd "$1" && pwd)" || { echo "FAIL: no folder $1"; exit 2; }
APP="${2%/}"
APPNAME="$(basename "$APP")"
. "$here/env.sh" || exit 1

eval "$("$EFX_PY" "$here/project.py" "$PROJ" | sed -E 's/^([A-Z]+)=(.*)$/P_\1='"'"'\2'"'"'/')"
[ -n "${P_NAME:-}" ] || { echo "FAIL: no Efinity project in $PROJ"; exit 2; }
echo "PROJECT $P_NAME $P_DEVICE SoC=$P_SOC"

APPDIR=""; SOCDIR=""
for d in "$PROJ"/embedded_sw/*/; do
    d="${d%/}"
    case "$d" in *_bak) continue ;; esac   # old firmware folder left by an SoC upgrade (Efinity 2026.2+)
    for c in "$d/software/standalone/$APP" "$d"/software/standalone/*/"$APP"; do
        if [ -f "$c/makefile" ]; then APPDIR="$c"; SOCDIR="$d"; fi
    done
done
[ -n "$APPDIR" ] || { echo "FAIL: no app $APP under $PROJ/embedded_sw/*/software/standalone[/category]"; exit 2; }
LOG="$PROJ/outflow"
mkdir -p "$LOG"
SKIPIP=""; SKIPFPGA=""; MAPONLY=""
for x in "${3:-}" "${4:-}" "${5:-}"; do
    [ "$x" = "skip-ip" ] && SKIPIP=1
    [ "$x" = "skip-fpga" ] && SKIPFPGA=1
    [ "$x" = "map-only" ] && MAPONLY="--map-only"
done

if [ -z "$SKIPIP" ]; then
    if ! "$EFX_PY" "$here/gen_sapphire.py" "$PROJ" > "$LOG/sapphire_gen.log" 2>&1; then
        cat "$LOG/sapphire_gen.log"; echo "FAIL: Sapphire generation"; exit 1
    fi
    echo "SAPPHIRE PASS"
fi

if [ -z "$SKIPFPGA" ]; then
    "$EFX_PY" "$here/fpga.py" "$PROJ" $MAPONLY || exit 1
    [ -z "$MAPONLY" ] || exit 0
    "$EFX_PY" "$here/timing.py" "$PROJ" "$P_NAME" || exit 1
fi

# Only now: on a fresh clone the BSP folder does not exist until the SoC has been generated.
# The BSP makefiles build BSP_PATH from BSP; set it from the generated bsp/efinix/<dir> when unset.
if [ -z "${BSP:-}" ]; then
    for b in "$SOCDIR"/bsp/efinix/*/; do [ -d "$b" ] && BSP="efinix/$(basename "$b")"; done
    export BSP
fi
# "all" by name: in the TinyML makefiles it is not the first target, so plain make only creates build/.
if ! (cd "$APPDIR" && make all) > "$LOG/firmware_$APPNAME.log" 2>&1; then
    tail -n 30 "$LOG/firmware_$APPNAME.log"; echo "FAIL: firmware make"; exit 1
fi
[ -f "$APPDIR/build/$APPNAME.bin" ] || { echo "FAIL: $APPNAME.bin not produced"; exit 1; }
echo "FIRMWARE PASS $APPDIR/build/$APPNAME.bin"
echo "BUILD PASS"
