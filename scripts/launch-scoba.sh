#!/usr/bin/env bash
set -euo pipefail

resolve_root() {
    local cand
    for cand in \
        "${SC2_PROJECT_ROOT:-}" \
        "$(cd -- "$(dirname -- "${0:-.}")/.." && pwd)" \
        "$PWD" \
        "$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-.}")/.." && pwd)"; do
        if [ -n "$cand" ] && [ -f "$cand/scripts/stage-map.py" ]; then
            printf '%s\n' "$cand"
            return 0
        fi
    done
    return 1
}
ROOT_DIR="$(resolve_root)" || { printf 'ERROR: cannot locate project root\n' >&2; exit 1; }
# shellcheck source=env/gpu-env.sh
source "$ROOT_DIR/env/gpu-env.sh" || exit 1  # the shell names the cause
sc2_apply_gpu_env
if [ "${SC2_PLAYTEST_ACTIVE:-}" != "1" ]; then
    exec bash "$ROOT_DIR/scripts/playtest.sh" launch
fi
# shellcheck source=paths.sh
source "$ROOT_DIR/scripts/paths.sh" || exit 1

UV_BIN="${UV_BIN:-uv}"
if [ "${UV_BIN#/}" = "$UV_BIN" ]; then
    if ! UV_BIN="$(command -v "$UV_BIN")"; then
        printf 'ERROR: uv not found\n' >&2
        exit 1
    fi
fi
[ -x "$UV_BIN" ] || { printf 'ERROR: uv not executable: %s\n' "$UV_BIN" >&2; exit 1; }

LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/scoba"
mkdir -p "$LOG_DIR"
exec >>"$LOG_DIR/launcher.log" 2>&1

MAP_NAME="SCOBA.SC2Map"
MAP_SOURCE="${SC2_MAP_SOURCE:-$SC2_BUILT_MAP}"
if [ ! -e "$MAP_SOURCE" ]; then
    MAP_SOURCE="$ROOT_DIR/src/$MAP_NAME"
fi
if [ ! -e "$MAP_SOURCE" ]; then
    MAP_SOURCE="$ROOT_DIR/$MAP_NAME"
fi

STEAM_ROOT="${STEAM_ROOT:-$HOME/.var/app/com.valvesoftware.Steam/data/Steam}"
SC2_DIR="$SC2_INSTALL"
SC2_EXE="$SC2_DIR/StarCraft II.exe"
SC2_SWITCHER="$SC2_DIR/Support64/SC2Switcher_x64.exe"
MAP_DIR="$SC2_DIR/Maps"
MAP_TARGET="$MAP_DIR/$MAP_NAME"
CACHE_DIR="$SC2_MAP_CACHE/$MAP_NAME"
SC2_LAUNCH_ARGS=(-run "$MAP_NAME" -displaymode "${SC2_DISPLAYMODE:-0}" -preload 1 -NoUserCheats -reloadcheck)

log() {
    printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

fail() {
    log "ERROR: $*" >&2
    exit 1
}

if [ -n "${LSFGVK_GPU:-}" ]; then
    log "gpu: game $DRI_PRIME, frame generation $LSFGVK_GPU"
else
    log "gpu: game $DRI_PRIME"
fi

[ -e "$MAP_SOURCE" ] || fail "map not found: $MAP_SOURCE"
[ -f "$SC2_EXE" ] || fail "StarCraft II not found: $SC2_EXE"

GE_PROTON_DIR=""
for candidate in "$STEAM_ROOT"/compatibilitytools.d/GE-Proton*/; do
    if [ -x "$candidate/proton" ]; then
        GE_PROTON_DIR="${candidate%/}"
        break
    fi
done
[ -n "$GE_PROTON_DIR" ] || fail "GE-Proton not found under $STEAM_ROOT/compatibilitytools.d"

log "source: $MAP_SOURCE"
if [ "${SC2_KEEP_RUNNING:-0}" != "1" ]; then
    "$UV_BIN" run python "$ROOT_DIR/scripts/kill-sc2.py"
fi
if [ -e "$CACHE_DIR" ]; then
    log "clearing cache: $CACHE_DIR"
    rm -rf "$CACHE_DIR"
fi
mkdir -p "$MAP_DIR"
"$UV_BIN" run python "$ROOT_DIR/scripts/stage-map.py" "$MAP_SOURCE" "$MAP_TARGET"
if [ -d "$MAP_SOURCE" ]; then
    diff -r "$MAP_SOURCE" "$MAP_TARGET" >"$LOG_DIR/stage-check.log" || fail "staged map does not match source"
elif ! cmp -s "$MAP_SOURCE" "$MAP_TARGET"; then
    fail "staged map does not match source"
fi
if [ -f "$MAP_TARGET/BuildStamp.txt" ]; then
    log "stamp: $(cat "$MAP_TARGET/BuildStamp.txt")"
fi
if [ -d "$MAP_SOURCE" ]; then
    DOCS_DIR="$SC2_DOCUMENTS"
    (cd "$ROOT_DIR/scripts" && PYTHONPATH="$ROOT_DIR/scripts" "$UV_BIN" run python -m m3dump.dump_m3_clip_metrics --map "$MAP_SOURCE" --docs "$DOCS_DIR") >>"$LOG_DIR/clip-metrics.log" 2>&1
    log "clip metrics: $DOCS_DIR/Banks/SCOBACLIPMETRICS.SC2Bank"
fi

export STEAM_COMPAT_CLIENT_INSTALL_PATH="$STEAM_ROOT"
export STEAM_COMPAT_DATA_PATH="$BNET_PREFIX"
export WINE_SIMULATE_WRITECOPY=1
export PROTON_USE_NTSYNC=1
# The game takes keys straight from X, not through the session's input method (operator 2026-11-27).
export XMODIFIERS=@im=none
export SC2_WINDOW_WIDTH="${SC2_WINDOW_WIDTH:-1920}"
export SC2_WINDOW_HEIGHT="${SC2_WINDOW_HEIGHT:-1080}"
# Borderless window (operator 2026-12-02): Wine draws no frame or title bar
# on the game's window. Wine's per-program X11 setting "Decorated", set on
# every launch, so a launch without it gets the frame back.
SC2_BORDERLESS="${SC2_BORDERLESS:-0}"
case "$SC2_BORDERLESS" in
    1) SC2_DECORATED="N" ;;
    0) SC2_DECORATED="Y" ;;
    *) fail "SC2_BORDERLESS must be 0 or 1, not $SC2_BORDERLESS" ;;
esac
SC2_DECORATED_KEY='HKCU\Software\Wine\AppDefaults\SC2_x64.exe\X11 Driver'
log "window: ${SC2_WINDOW_WIDTH}x${SC2_WINDOW_HEIGHT}, borderless $SC2_BORDERLESS (Decorated=$SC2_DECORATED)"

# ReShade CRT wrap (SPEC-RESHADE-CRT). SCOBA_RESHADE=1 stages the pinned
# ReShade d3d9 proxy and the native HLSL compiler beside SC2_x64.exe, so the
# game loads ReShade above DXVK's d3d9. Every other launch removes the
# staged files again: the plain and FG entries stay clean.
SCOBA_RESHADE="${SCOBA_RESHADE:-0}"
case "$SCOBA_RESHADE" in
    0|1) ;;
    *) fail "SCOBA_RESHADE must be 0 or 1, not $SCOBA_RESHADE" ;;
esac
RESHADE_HOME="${SCOBA_RESHADE_HOME:-$SC2_BUILD/reshade}"
GAME_EXE_DIR=""
for candidate in "$SC2_DIR"/Versions/Base*/; do
    if [ -f "$candidate/SC2_x64.exe" ]; then
        GAME_EXE_DIR="${candidate%/}"
    fi
done

# The pinned sha256 of a staged DLL, from the install's pin record.
reshade_pin() {
    [ -f "$RESHADE_HOME/pins.txt" ] || return 1
    awk -v n="$1" '$1 == n {print $2}' "$RESHADE_HOME/pins.txt"
}

# Remove only files that match the pins: a d3d9.dll someone else placed is
# never touched.
reshade_unstage() {
    local name pin_name file want
    [ -n "$GAME_EXE_DIR" ] || return 0
    for name in d3d9.dll d3dcompiler_47.dll; do
        file="$GAME_EXE_DIR/$name"
        [ -f "$file" ] || continue
        # The pin record names the source DLL: ReShade64.dll stages as d3d9.dll.
        pin_name="$name"
        [ "$name" != d3d9.dll ] || pin_name="ReShade64.dll"
        want="$(reshade_pin "$pin_name")" || continue
        [ -n "$want" ] || continue
        if [ "$(sha256sum "$file" | cut -d' ' -f1)" = "$want" ]; then
            rm -f "$file"
            log "reshade: removed staged $name"
        fi
    done
}

if [ "$SCOBA_RESHADE" = "1" ]; then
    [ -n "$GAME_EXE_DIR" ] || fail "no SC2_x64.exe under $SC2_DIR/Versions"
    [ -f "$RESHADE_HOME/ReShade64.dll" ] && [ -f "$RESHADE_HOME/game/ReShadePreset.ini" ] \
        || fail "reshade install not found: $RESHADE_HOME (run: make install-reshade)"
    [ -e "$BNET_PREFIX/${SC2_WINE_DRIVE%/*}/dosdevices/z:" ] \
        || fail "the prefix maps no Z: drive: $BNET_PREFIX/${SC2_WINE_DRIVE%/*}/dosdevices/z:"
    if ! cmp -s "$RESHADE_HOME/ReShade64.dll" "$GAME_EXE_DIR/d3d9.dll"; then
        cp -f "$RESHADE_HOME/ReShade64.dll" "$GAME_EXE_DIR/d3d9.dll"
    fi
    if ! cmp -s "$RESHADE_HOME/d3dcompiler_47.dll" "$GAME_EXE_DIR/d3dcompiler_47.dll"; then
        cp -f "$RESHADE_HOME/d3dcompiler_47.dll" "$GAME_EXE_DIR/d3dcompiler_47.dll"
    fi
    RESHADE_BASE_PATH_OVERRIDE="Z:${RESHADE_HOME//\//\\}\\game"
    export RESHADE_BASE_PATH_OVERRIDE
    export WINEDLLOVERRIDES="d3d9=n,b;d3dcompiler_47=n,b${WINEDLLOVERRIDES:+;$WINEDLLOVERRIDES}"
    log "reshade: CRT_Royale preset, base $RESHADE_BASE_PATH_OVERRIDE (d3d9=n,b;d3dcompiler_47=n,b)"
else
    reshade_unstage
fi

if [ "${DRY_RUN:-0}" = "1" ]; then
    log "map: $MAP_TARGET"
    log "proton: $GE_PROTON_DIR/proton"
    if [ -f "$SC2_SWITCHER" ]; then
        log "command: $SC2_SWITCHER ${SC2_LAUNCH_ARGS[*]}"
    else
        log "command: $SC2_EXE ${SC2_LAUNCH_ARGS[*]}"
    fi
    exit 0
fi

log "launching $MAP_NAME"
cd "$SC2_DIR"

# Window size, shadowmapsize=8192 and TerrainTextureSize=2048 (operator 2026-11-16), written to Variables.txt on every launch.
if ! "$UV_BIN" run python "$ROOT_DIR/scripts/sc2-configure-window.py"; then
    fail "could not configure Variables.txt (window size, shadowmapsize, TerrainTextureSize)"
fi
if ! "$GE_PROTON_DIR/proton" run reg add "$SC2_DECORATED_KEY" /v Decorated /t REG_SZ /d "$SC2_DECORATED" /f; then
    fail "could not set Decorated=$SC2_DECORATED in $SC2_DECORATED_KEY"
fi

if [ -f "$SC2_SWITCHER" ]; then
    exec "$GE_PROTON_DIR/proton" run "$SC2_SWITCHER" "${SC2_LAUNCH_ARGS[@]}"
fi

exec "$GE_PROTON_DIR/proton" run "$SC2_EXE" "${SC2_LAUNCH_ARGS[@]}"
