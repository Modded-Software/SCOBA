# ReShade CRT provisioning (SPEC-RESHADE-CRT). Sourced by deps.sh, not run.
#
# Downloads ReShade, the native d3dcompiler_47.dll ReShade's FX compiler
# needs (Proton ships only the Wine builtin), the crt-royale shader and
# ReShade.fxh, each at a pinned sha256, and installs them to
# SC2_BUILD/reshade with the preset of scripts/setup/reshade/. The launcher
# (scripts/launch-scoba.sh) stages the two DLLs beside SC2_x64.exe for a
# SCOBA_RESHADE=1 launch and points RESHADE_BASE_PATH_OVERRIDE at the game
# folder installed here.
#
# From deps.sh: die, say, ROOT_DIR, SC2_BUILD, SC2_TMP.
# Other settings:
#   RESHADE_HOME  the install (default: SC2_BUILD/reshade)

RESHADE_VERSION="6.8.0"
RESHADE_SETUP_URL="https://reshade.me/downloads/ReShade_Setup_$RESHADE_VERSION.exe"
RESHADE_SETUP_SHA256="207aea16205fbf952bc8fe1879966672454cf04002e7ad34237c7990a5b3c0b4"
RESHADE_DLL_SHA256="b2945c29e7095491a901746b400e58db9b1592ab092bacf2a888ce37f02d08da"
# The winetricks source of the native d3dcompiler_47.dll: the Firefox
# installer carries it, and its sha256 is the one winetricks pins.
RESHADE_FF_VERSION="62.0.3"
RESHADE_FF_URL="https://download-installer.cdn.mozilla.net/pub/firefox/releases/$RESHADE_FF_VERSION/win64/ach/Firefox%20Setup%20$RESHADE_FF_VERSION.exe"
RESHADE_FF_SHA256="721977f36c008af2b637aedd3f1b529f3cfed6feb10f68ebe17469acb1934986"
RESHADE_D3DC_SHA256="0427b16ffb7d2f6f2d611cc9f0520f42c70bcbfbdc2fc0d47e8735fd1c79a308"
# crt-royale: TroggleMonkey's libretro shader, ReShade port by akgunter,
# GPL-2.0. The package crosire's own EffectPackages.ini names.
RESHADE_CRT_TAG="v2.1.0"
RESHADE_CRT_URL="https://codeload.github.com/akgunter/crt-royale-reshade/tar.gz/refs/tags/$RESHADE_CRT_TAG"
RESHADE_CRT_TARBALL_SHA256="cf8f08e8dfdc52afb5597ded9e8f43dab66bdb595d28d63c971b214a2e5ddf6c"
RESHADE_CRT_FX_SHA256="dda1974c96f3da77e4b0dca7b8347d915588f8ddf875fbd51a8a7296fdeecba9"
# The one header crt-royale includes from the standard shader repository.
# Pinned by content: a change upstream stops the install until re-pinned.
RESHADE_FXH_URL="https://raw.githubusercontent.com/crosire/reshade-shaders/master/Shaders/ReShade.fxh"
RESHADE_FXH_SHA256="6dabfbbaf968c3871905d2ea17f96572ff7b1cec01310b5d0e5252b66b30174f"
RESHADE_HOME="${RESHADE_HOME:-$SC2_BUILD/reshade}"
RESHADE_TEMPLATES="$ROOT_DIR/scripts/setup/reshade"
RESHADE_CRT_PATCHES="$ROOT_DIR/scripts/setup/patches/crt-royale"

reshade_sha256() {
    sha256sum "$1" | cut -d' ' -f1
}

# expect_sha <file> <want> <what>: stop when the download is not the pin.
expect_sha() {
    local got
    got="$(reshade_sha256 "$1")"
    [[ "$got" == "$2" ]] || die "$3 sha256 is $got, not $2; the download changed, re-pin it"
}

# The pins an install comes from, written to $RESHADE_HOME/pins.txt. The
# launcher reads the two DLL lines to know which staged files are its own.
reshade_pins() {
    local patch
    printf 'reshade %s %s\n' "$RESHADE_VERSION" "$RESHADE_SETUP_SHA256"
    printf 'ReShade64.dll %s\n' "$RESHADE_DLL_SHA256"
    printf 'firefox %s %s\n' "$RESHADE_FF_VERSION" "$RESHADE_FF_SHA256"
    printf 'd3dcompiler_47.dll %s\n' "$RESHADE_D3DC_SHA256"
    printf 'crt-royale %s %s\n' "$RESHADE_CRT_TAG" "$RESHADE_CRT_TARBALL_SHA256"
    printf 'crt-royale.fx %s\n' "$RESHADE_CRT_FX_SHA256"
    printf 'ReShade.fxh %s\n' "$RESHADE_FXH_SHA256"
    printf 'ReShade.ini %s\n' "$(reshade_sha256 "$RESHADE_TEMPLATES/ReShade.ini")"
    printf 'ReShadePreset.ini %s\n' "$(reshade_sha256 "$RESHADE_TEMPLATES/ReShadePreset.ini")"
    for patch in "$RESHADE_CRT_PATCHES"/*.patch; do
        [[ -f "$patch" ]] || continue
        printf 'patch %s %s\n' "$(basename "$patch")" "$(reshade_sha256 "$patch")"
    done
}

reshade_is_pinned() {
    [[ -f "$RESHADE_HOME/pins.txt" ]] || return 1
    [[ "$(<"$RESHADE_HOME/pins.txt")" == "$(reshade_pins)" ]] || return 1
    local file
    for file in \
        "$RESHADE_HOME/ReShade64.dll" \
        "$RESHADE_HOME/d3dcompiler_47.dll" \
        "$RESHADE_HOME/game/ReShade.ini" \
        "$RESHADE_HOME/game/ReShadePreset.ini" \
        "$RESHADE_HOME/game/reshade-shaders/Shaders/crt-royale.fx" \
        "$RESHADE_HOME/game/reshade-shaders/Shaders/crt-royale/lib/user-settings.fxh" \
        "$RESHADE_HOME/game/reshade-shaders/Shaders/ReShade.fxh"; do
        [[ -f "$file" ]] || return 1
    done
}

# fetch <url> <file> <sha256> <what>
fetch() {
    say "downloading $4"
    curl -fsSL "$1" -o "$2" || die "cannot download $4: $1"
    expect_sha "$2" "$3" "$4"
}

cmd_reshade() {
    : "${SC2_TMP:?SC2_TMP is not set: run this through make (SPEC-PATHS)}"
    if reshade_is_pinned; then
        say "reshade $RESHADE_VERSION with crt-royale $RESHADE_CRT_TAG already installed: $RESHADE_HOME"
        return 0
    fi
    local tool
    for tool in curl 7z tar patch sha256sum; do
        [[ -n "$(command -v "$tool")" ]] || die "$tool is not installed, needed to provision ReShade"
    done
    [[ -f "$RESHADE_TEMPLATES/ReShade.ini" ]] || die "missing template: $RESHADE_TEMPLATES/ReShade.ini"
    [[ -f "$RESHADE_TEMPLATES/ReShadePreset.ini" ]] || die "missing template: $RESHADE_TEMPLATES/ReShadePreset.ini"
    local tmp="$SC2_TMP/reshade-install"
    rm -rf "${tmp:?}"
    mkdir -p "$tmp" "$RESHADE_HOME/game/reshade-shaders/Shaders" "$RESHADE_HOME/game/reshade-shaders/Textures"

    # ReShade itself: the setup tool is a 7z archive; the 64-bit DLL is the
    # d3d9 proxy the launcher stages beside SC2_x64.exe.
    fetch "$RESHADE_SETUP_URL" "$tmp/ReShade_Setup_$RESHADE_VERSION.exe" "$RESHADE_SETUP_SHA256" "ReShade $RESHADE_VERSION setup"
    7z -y e "$tmp/ReShade_Setup_$RESHADE_VERSION.exe" -o"$tmp/reshade" ReShade64.dll >"$tmp/7z-reshade.log" 2>&1 \
        || die "cannot extract ReShade64.dll from the setup tool (log: $tmp/7z-reshade.log)"
    expect_sha "$tmp/reshade/ReShade64.dll" "$RESHADE_DLL_SHA256" "ReShade64.dll"
    install -m 644 "$tmp/reshade/ReShade64.dll" "$RESHADE_HOME/ReShade64.dll"

    # The native HLSL compiler: ReShade's FX compiler does not run on the
    # Wine builtin d3dcompiler_47.dll that Proton ships.
    fetch "$RESHADE_FF_URL" "$tmp/firefox.exe" "$RESHADE_FF_SHA256" "Firefox $RESHADE_FF_VERSION (carries d3dcompiler_47.dll)"
    7z -y e "$tmp/firefox.exe" -o"$tmp/ff" "core/d3dcompiler_47.dll" >"$tmp/7z-ff.log" 2>&1 \
        || die "cannot extract d3dcompiler_47.dll from the Firefox installer (log: $tmp/7z-ff.log)"
    expect_sha "$tmp/ff/d3dcompiler_47.dll" "$RESHADE_D3DC_SHA256" "d3dcompiler_47.dll"
    install -m 644 "$tmp/ff/d3dcompiler_47.dll" "$RESHADE_HOME/d3dcompiler_47.dll"

    # crt-royale at its tag: the effect, its include tree and its licence.
    fetch "$RESHADE_CRT_URL" "$tmp/crt.tar.gz" "$RESHADE_CRT_TARBALL_SHA256" "crt-royale $RESHADE_CRT_TAG"
    tar -xzf "$tmp/crt.tar.gz" -C "$tmp" || die "cannot extract crt-royale"
    local crt="$tmp/crt-royale-reshade-${RESHADE_CRT_TAG#v}"
    [[ -d "$crt/reshade-shaders/Shaders" ]] || die "crt-royale archive has no reshade-shaders/Shaders"
    expect_sha "$crt/reshade-shaders/Shaders/crt-royale.fx" "$RESHADE_CRT_FX_SHA256" "crt-royale.fx"
    # The DX9 fix of the masked-scanlines buffer (SPEC-RESHADE-CRT 4).
    # patch, not git apply: the unpacked archive is no git work tree.
    local patch
    for patch in "$RESHADE_CRT_PATCHES"/*.patch; do
        [[ -f "$patch" ]] || continue
        patch -p1 -d "$crt" < "$patch" || die "patch $(basename "$patch") does not apply to crt-royale $RESHADE_CRT_TAG"
    done
    cp -r "$crt/reshade-shaders/Shaders/." "$RESHADE_HOME/game/reshade-shaders/Shaders/"
    install -m 644 "$crt/LICENSE.TXT" "$RESHADE_HOME/game/LICENSE-crt-royale.TXT"

    fetch "$RESHADE_FXH_URL" "$tmp/ReShade.fxh" "$RESHADE_FXH_SHA256" "ReShade.fxh"
    install -m 644 "$tmp/ReShade.fxh" "$RESHADE_HOME/game/reshade-shaders/Shaders/ReShade.fxh"

    # The config and the CRT preset. Relative paths resolve against the
    # base path the launcher sets (RESHADE_BASE_PATH_OVERRIDE), this game
    # folder, so nothing here names a machine path.
    install -m 644 "$RESHADE_TEMPLATES/ReShade.ini" "$RESHADE_HOME/game/ReShade.ini"
    install -m 644 "$RESHADE_TEMPLATES/ReShadePreset.ini" "$RESHADE_HOME/game/ReShadePreset.ini"

    reshade_pins >"$RESHADE_HOME/pins.txt"
    rm -rf "${tmp:?}"
    reshade_is_pinned || die "the install at $RESHADE_HOME does not match its pins"
    say "installed reshade $RESHADE_VERSION with crt-royale $RESHADE_CRT_TAG: $RESHADE_HOME"
}

# The deps.sh check line: only the SCOBA CRT entry needs this install.
reshade_report() {
    if reshade_is_pinned; then
        report OK reshade "$RESHADE_HOME ($RESHADE_VERSION, crt-royale $RESHADE_CRT_TAG)"
    else
        report OPTIONAL reshade "not installed; only the SCOBA CRT entry needs it (make install-reshade)"
    fi
}
