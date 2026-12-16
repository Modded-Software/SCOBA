#!/usr/bin/env bash
set -euo pipefail

# The script may run from a file descriptor (/proc/self/fd/N): its own path
# then names no project. SC2_PROJECT_ROOT, the working folder, then $0.
if [ -n "${SC2_PROJECT_ROOT:-}" ] && [ -f "$SC2_PROJECT_ROOT/scripts/playtest.sh" ]; then
    ROOT_DIR="$SC2_PROJECT_ROOT"
elif [ -f "$PWD/scripts/playtest.sh" ]; then
    ROOT_DIR="$PWD"
else
    ROOT_DIR="$(cd -- "$(dirname -- "$0")/.." && pwd)"
fi
export SC2_PROJECT_ROOT="$ROOT_DIR"
# Every path below comes from here (SPEC-PATHS).
# shellcheck source=paths.sh
source "$ROOT_DIR/scripts/paths.sh" || exit 1
paths_check_device
paths_uv
OUT_DIR="$SC2_OUT"
FRESH_MAP="$SC2_BUILT_MAP"

log() {
    printf '%s\n' "$*"
}

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

usage() {
    cat <<'EOF'
usage: scripts/playtest.sh <action> [group]

actions:
  build                  rebuild the map (SC2_BUILT_MAP) and stop
  host-tests             rebuild, then run the Python unittest suite for the tooling
  launch                 rebuild, then launch the fresh map
  launch-built           no build: launch the map as it was last built
  launch-check           rebuild, launch, and check runtime logs
  combat [group]         rebuild, build combat test map, run one scenario group
                         (idle, single, auto, cancel, wasd, keys, hold, button, switch,
                         pose, kerrigan, camheight) or the full suite when no group is given
  tps [group]            rebuild, build tps test map, run one scenario group
                         (move, cursor, aim, head, target, pick, shot, hold, pose) or the full suite when no group is given
  jump [group]           rebuild, build jump test map, run one scenario group
                         (arc, body, hero) or the full suite when no group is given
  slowwalk [group]       rebuild, build slow walk test map, run one scenario group
                         (walk, mode, hero, stat, jump) or the full suite when no group is given
  intro [group]          rebuild, build intro test map, run one scenario group
                         (boot, shots, wrap, gate, deploy; boot always runs) or the full suite
  herodrop [group]       rebuild, build hero drop test map, run one scenario group
                         (main, alive, loop, seat2, leave, wave) or all; only wave fires the real wave
  roster                 rebuild, build roster test map, run it (seats, owners, alliances)
  unitscale [group]      rebuild, build unit scale test map, run one scenario group
                         (stats, acquire) or the full suite; only on the operator's word
  podbirth               rebuild, build pod Birth test map, run it
  aimdof                 rebuild, sweep 10 aim near-DOF datapoints (operator check)
  skyduel                rebuild, check the three MengskBC spots and heights, Leviathan hidden
  aircreep [group]       rebuild, build air creep test map, run one scenario group
                         (timer, wave, route, fight, ground, cap, balance) or the full suite
  ui                     rebuild, check stats and abilities panels stay open on XP
  progress [group]       rebuild, build progression test map, run one scenario group
                         (hero, stats, xp, bounty, hire, weapon, floater, save) or the full suite
  upgrades [group]       rebuild, build upgrades test map, run one scenario group
                         (panel, buy, save, passive, jump, dash, grenade, army,
                         angel) or the full suite
  zones [group]          rebuild, build zone control test map, run one scenario group
                         (rule, income, chat, hk) or the full suite
  hurt [group]           rebuild, build damage indicator test map, run one scenario group
                         (shake, blur, splats, arc, scene) or the full suite
  radial [group]         rebuild, build radial menu test map, run one scenario group
                         (keys, pick) or the full suite
  baseai [group]         rebuild, build base AI test map, run one scenario group
                         (probe) or the full suite
  aim                    rebuild, build aim test map, run aim profile
  motion                 rebuild, build motion test map, run motion profile
  controls               rebuild, build controls test map, run controls profile
  pitch                  rebuild, build pitch test map, run 10-second pitch playtest
  aimfreeze              rebuild, build aim freeze test map, run 10-second hold test
  treepath               rebuild, build tree and spore pathing test map, run it
  fprot                  rebuild, build footprint rotation probe map, run it
  flora                  rebuild, build flora and lane hazard test map, run it
  crushtest [group]      rebuild, build the grass crush test map, run one scenario group
                         (crush, foot) or the full suite when no group is given
  defenses [group]       rebuild, build the map defense test map, run one scenario group
                         (stats, sunken, spore; placed always runs) or the full suite
  waterprobe             rebuild, build the water test probe map, run it
  ground                 rebuild, engine ground vs render ground, flyer over a
                         hill
  hdbake                 rebuild, then a map with a unit and an actor HD bake:
                         the made model entries in the game (SPEC-HD-TEXTURES E-1)
  loadwait               rebuild, then a map that keeps the wait for a key: no game
                         for 90 s with no input, the game after a key (about 2 min)
  waterfeat              rebuild, water features: carved ground, pool pathing,
                         a walk into each pool, the pipe unit
  dissolveview           rebuild, build the doodad physics view map, launch it
                         for manual viewing (bank SCOBADISSOLVE)
  dropview               rebuild, build the hero pod watch map, launch it: intro
                         deploy, hero killed, revive pod (operator judges)
  picklog                rebuild, build the pick log map, launch it for manual play;
                         the log goes to the SCOBAPNCPROBE bank, section picklog
  build-profile <name>   rebuild, build one profile map, stop
  run-profile <name>     rebuild, build one profile map, run it
  rerun <name> [group]   no build: run the profile map as last built again;
                         the group must be the one it was built with

environment:
  SC2_KEEP_OPEN=1        operator mode: check and write the summary as usual,
                         then leave StarCraft II running to play on
  SC2_BUILD_PROFILE=1    the build writes one cProfile file per step into
                         $SC2_OUT/build-profile
  paths                  env/paths.conf, read by scripts/paths.sh (SPEC-PATHS);
                         a variable set in the environment wins
EOF
}

run_python() {
    "$UV_BIN" run python "$@"
}

# A Python module of scripts/, as make's PYMOD runs it.
run_module() {
    (cd "$ROOT_DIR/scripts" && PYTHONPATH="$ROOT_DIR/scripts" "$UV_BIN" --project "$ROOT_DIR" run python -m "$@")
}

fresh_build() {
    log "fresh build: $ROOT_DIR/src/SCOBA.SC2Map"
    if [ "${SC2_BUILD_PROFILE:-0}" = 1 ]; then
        run_module mapbuild build --profile
    else
        run_module mapbuild build
    fi
    [ -f "$FRESH_MAP/BuildStamp.txt" ] || fail "fresh build missing BuildStamp.txt"
    [ -f "$SC2_BUILD_STAMP" ] || fail "fresh build missing build stamp"
    log "fresh build stamp: $(cat "$SC2_BUILD_STAMP")"
    if [ -f "$FRESH_MAP/BuildManifest.txt" ]; then
        log "fresh map manifest sha256: $(sha256sum "$FRESH_MAP/BuildManifest.txt" | cut -d' ' -f1)"
    fi
}

# The profiles, their maps and timeouts: scripts/testkit/profiles/registry.py.
testmap() {
    run_python "$ROOT_DIR/scripts/testmap.py" "$@"
}

build_profile() {
    log "building profile map: $1"
    testmap build "$1"
}

run_profile() {
    build_profile "$1"
    testmap run "$1" --launch-timeout "${SC2_LAUNCH_TIMEOUT:-60}"
}

ACTION="${1:-}"
if [ -z "$ACTION" ]; then
    usage >&2
    exit 2
fi
shift

export SC2_PLAYTEST_ACTIVE=1
# launch-built (operator 2026-11-20): launch the map as it was last built,
# with no build step. Nothing else skips the build.
if [ "$ACTION" = launch-built ]; then
    [ -f "$FRESH_MAP/BuildStamp.txt" ] || fail "no built map: $FRESH_MAP (run: scripts/playtest.sh build)"
    log "launching the built map, no build: stamp $(cat "$FRESH_MAP/BuildStamp.txt")"
    export SC2_MAP_SOURCE="$FRESH_MAP"
    exec bash "$ROOT_DIR/scripts/launch-scoba.sh"
fi
# rerun (operator 2026-12-13): run a profile map again as it was last built,
# with no build step, e.g. a probe that needs the operator's input a second
# time. The group is baked into the map at its build; the one given here only
# sets the case timeout and must match it.
if [ "$ACTION" = rerun ]; then
    [ $# -ge 1 ] || fail "rerun needs a profile"
    testmap check "$1"
    [ -f "$SC2_BUILD_STAMP" ] || fail "no build stamp: run the profile once first"
    log "rerun, no build: profile $1, group ${2:-all}, stamp $(cat "$SC2_BUILD_STAMP")"
    export SC2_TEST_GROUP="${2:-all}"
    testmap run "$1" --launch-timeout "${SC2_LAUNCH_TIMEOUT:-60}"
    log "done: rerun"
    exit 0
fi
# Any other action is a test profile: a wrong name stops here, before the build.
case "$ACTION" in
    build|host-tests|launch|launch-check|picklog|dissolveview|dropview) ;;
    build-profile|run-profile)
        [ $# -ge 1 ] || fail "$ACTION needs a profile"
        testmap check "$1"
        ;;
    *)
        testmap check "$ACTION" || {
            usage >&2
            exit 2
        }
        ;;
esac
fresh_build

case "$ACTION" in
    build)
        ;;
    host-tests)
        # In parallel (pytest-xdist, operator 2026-12-07). Settings:
        # [tool.pytest.ini_options] in pyproject.toml.
        run_module pytest -n "${SC2_TEST_JOBS:-auto}" "$ROOT_DIR/scripts/testkit/tests"
        ;;
    launch)
        export SC2_MAP_SOURCE="$FRESH_MAP"
        exec bash "$ROOT_DIR/scripts/launch-scoba.sh"
        ;;
    launch-check)
        export SC2_MAP_SOURCE="$FRESH_MAP"
        exec bash "$ROOT_DIR/scripts/launch-and-check.sh"
        ;;
    picklog)
        export SC2_TEST_GROUP=picklog
        build_profile pncprobe
        export SC2_MAP_SOURCE="$OUT_DIR/SCOBA256_pncprobe.SC2Map"
        exec bash "$ROOT_DIR/scripts/launch-scoba.sh"
        ;;
    dissolveview)
        run_module testkit.profiles.dissolveview
        export SC2_MAP_SOURCE="$OUT_DIR/SCOBA256_dissolveview.SC2Map"
        exec bash "$ROOT_DIR/scripts/launch-scoba.sh"
        ;;
    dropview)
        run_module testkit.profiles.dropview
        export SC2_MAP_SOURCE="$OUT_DIR/SCOBA256_dropview.SC2Map"
        exec bash "$ROOT_DIR/scripts/launch-scoba.sh"
        ;;
    build-profile)
        build_profile "$1"
        ;;
    run-profile)
        run_profile "$1"
        ;;
    *)
        # A test profile (checked above); the word after it names its group.
        export SC2_TEST_GROUP="${1:-all}"
        run_profile "$ACTION"
        ;;
esac

log "done: $ACTION"
