#!/usr/bin/env bash
# Bring the Jetsons on a Linux PC up to date and start it. The Linux counterpart of update.ps1.
#
#   update.sh [--root <folder>] [--no-launch]
#
# Everything lands inside <folder> (/opt/jetsons on the machine) and nothing else is touched:
#   app/      the game's code, the newest commit of the main branch on GitHub
#   bin/      uv, which fetches Python 3.13 and the Python packages
#   python/   that Python
#   godot/    Godot, which draws the game's screen
#   state/    what is installed, so the next run only fetches what changed, and the logs
# machine.sh sets the PC up once (as root) and has the PC run this file at every start. Every step
# that needs the internet gives up quickly and the version already here starts, so a machine with no
# network still boots into the game.
#
# For trying a change before it is pushed:
#   JETSONS_CODE_TARBALL=<file.tar.gz>   use this archive of the repo in place of GitHub's main
#   JETSONS_HARDWARE=auto|real|virtual   real: the FAST boards. virtual: none, the keyboard plays.
#                                        auto (the default): real when a FAST board is on USB.
#   JETSONS_KIOSK=<command>              what puts the game on the screen (default: cage -s --)
set -u -o pipefail

# An update replaces this very file while it runs. bash reads a script a piece at a time, so the
# whole of it sits inside one pair of braces: read to the end before the first line runs.
{

REPO="davidvanderburgh/homebrew-pinball"
MEDIA="davidvanderburgh/homebrew-pinball-media"      # private: the clips and sounds
GAME="jetsons"
# Pinned downloads: the exact file, checked against its SHA-256 before it is used.
UV_URL="https://github.com/astral-sh/uv/releases/download/0.13.13/uv-x86_64-unknown-linux-gnu.tar.gz"
UV_SHA="f5721ccf97321af0b405ca7d615a830a332848e3dfb293bcd93e95c829ab37a9"
GODOT_URL="https://github.com/godotengine/godot/releases/download/4.7.2-stable/Godot_v4.7.2-stable_linux.x86_64.zip"
GODOT_SHA="cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4"
GODOT_EXE="Godot_v4.7.2-stable_linux.x86_64"

ROOT="${JETSONS_ROOT:-/opt/jetsons}"
LAUNCH=1
while [ $# -gt 0 ]; do
    case "$1" in
        --root) ROOT="$2"; shift 2 ;;
        --no-launch) LAUNCH=0; shift ;;
        *) echo "usage: update.sh [--root <folder>] [--no-launch]" >&2; exit 2 ;;
    esac
done
ROOT="$(cd "$ROOT" && pwd)" || exit 1
APP="$ROOT/app"
STATE="$ROOT/state"
BIN="$ROOT/bin"
TMP="$STATE/tmp"
PY="$APP/.venv/bin/python"
GODOT_BIN="$ROOT/godot/$GODOT_EXE"
mkdir -p "$STATE" "$BIN"

say() {
    echo "$*"
    echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$STATE/update.log"
}
stop() { STOPPED="$*"; return 1; }
read_state() { [ -f "$STATE/$1" ] && tr -d '\r\n' < "$STATE/$1"; return 0; }
write_state() { printf '%s\n' "$2" > "$STATE/$1"; }

get_pinned() {      # url, sha256, file name -> the file in $TMP, or stop if it is not the file we expect
    mkdir -p "$TMP"
    curl -fsSL --connect-timeout 10 --retry 2 -o "$TMP/$3" "$1" || stop "Could not download $3." || return 1
    if ! echo "$2  $TMP/$3" | sha256sum -c --status; then
        rm -f "$TMP/$3"
        stop "$3 did not download correctly (its checksum is wrong)." || return 1
    fi
}

wait_for_network() {
    # At power-on the game can be ready before Wi-Fi is. Give the network a few seconds, no more.
    [ "$LAUNCH" = 1 ] || return 0
    command -v ip >/dev/null || return 0
    for _ in $(seq 1 "${JETSONS_NET_WAIT:-15}"); do
        [ -n "$(ip route show default 2>/dev/null)" ] && return 0
        sleep 1
    done
    return 0
}

update_code() {
    # Bring app/ to the newest commit on GitHub. Only whole downloads are copied into place.
    local have want src
    have="$(read_state sha)"
    rm -rf "$TMP"; mkdir -p "$TMP/code"
    if [ -n "${JETSONS_CODE_TARBALL:-}" ]; then
        want="local-$(sha256sum "$JETSONS_CODE_TARBALL" | cut -c1-12)"
        [ "$want" = "$have" ] && [ -d "$APP" ] && return 0
        say "Using the code in $JETSONS_CODE_TARBALL..."
        tar -xzf "$JETSONS_CODE_TARBALL" -C "$TMP/code" || stop "Could not unpack $JETSONS_CODE_TARBALL." || return 1
    else
        wait_for_network
        want="$(curl -fsS --connect-timeout 5 --max-time 10 -H "Accept: application/vnd.github.sha" \
                -H "User-Agent: jetsons-updater" "https://api.github.com/repos/$REPO/commits/main" 2>/dev/null | tr -d '\r\n')"
        if ! [[ "$want" =~ ^[0-9a-f]{40}$ ]]; then
            [ -n "$have" ] && { say "Could not reach GitHub to check for updates. Starting the version already here."; return 0; }
            stop "Could not reach GitHub. Check the internet connection and try again." || return 1
        fi
        if [ "$want" = "$have" ] && [ -d "$APP" ]; then
            say "The game is up to date (version ${have:0:7})."
            return 0
        fi
        if [ -n "$have" ]; then say "Updating the game to version ${want:0:7}..."
        else say "Downloading the game (version ${want:0:7})..."; fi
        curl -fsSL --connect-timeout 10 --max-time 300 -o "$TMP/code.tar.gz" "https://github.com/$REPO/archive/$want.tar.gz" \
            && tar -xzf "$TMP/code.tar.gz" -C "$TMP/code" --strip-components=1 \
            || stop "The download of the new version stopped part way." || return 1
    fi
    src="$TMP/code"
    [ -f "$src/tools/run.py" ] || stop "The download is not the game's code." || return 1

    # Files the last version had and this one does not go away. Nothing else in app/ is touched:
    # the clips and sounds, the Python folder and the game's saved scores are not part of the download.
    (cd "$src" && find . -type f | LC_ALL=C sort) > "$TMP/files.txt"
    if [ -f "$STATE/files.txt" ]; then
        LC_ALL=C comm -23 "$STATE/files.txt" "$TMP/files.txt" | while IFS= read -r f; do rm -f "$APP/$f"; done
    fi
    mkdir -p "$APP"
    cp -a "$src/." "$APP/" || stop "Could not copy the new version into place." || return 1
    cp "$TMP/files.txt" "$STATE/files.txt"
    write_state sha "$want"
    sync -f "$APP" 2>/dev/null || true
}

install_tools() {
    if [ ! -x "$BIN/uv" ] || [ "$(read_state uv)" != "$UV_SHA" ]; then
        say "Downloading the Python installer (uv)..."
        get_pinned "$UV_URL" "$UV_SHA" uv.tar.gz || return 1
        tar -xzf "$TMP/uv.tar.gz" -C "$BIN" --strip-components=1 || stop "Could not unpack uv." || return 1
        write_state uv "$UV_SHA"
    fi
    if [ ! -x "$GODOT_BIN" ] || [ "$(read_state godot)" != "$GODOT_SHA" ]; then
        say "Downloading Godot, which draws the game's screen (78 MB)..."
        get_pinned "$GODOT_URL" "$GODOT_SHA" godot.zip || return 1
        rm -rf "$ROOT/godot.new"
        unzip -q "$TMP/godot.zip" -d "$ROOT/godot.new" && chmod +x "$ROOT/godot.new/$GODOT_EXE" \
            || stop "Could not unpack Godot." || return 1
        rm -rf "$ROOT/godot"; mv "$ROOT/godot.new" "$ROOT/godot"
        write_state godot "$GODOT_SHA"
    fi
}

install_python() {
    # The game's own Python and its packages, redone only when requirements.txt changes.
    export UV_PYTHON_INSTALL_DIR="$ROOT/python" UV_CACHE_DIR="$ROOT/uv-cache" UV_NO_PROGRESS=1
    local want
    want="$(sha256sum "$APP/requirements.txt" | cut -d' ' -f1)"
    [ -x "$PY" ] && [ "$(read_state requirements)" = "$want" ] && return 0
    if [ ! -x "$PY" ]; then
        say "Installing Python 3.13 for the game..."
        "$BIN/uv" venv --quiet --python 3.13 --managed-python "$APP/.venv" || stop "Could not install Python." || return 1
    fi
    say "Installing the pinball framework..."
    "$BIN/uv" pip install --quiet --python "$PY" -r "$APP/requirements.txt" \
        || stop "Could not install the pinball framework." || return 1
    write_state requirements "$want"
}

install_addon() {
    "$PY" "$APP/tools/setup_gmc.py" > /dev/null || stop "Could not fetch the display add-on." || return 1
}

sync_media() {
    # The cartoon clips and sounds are not public: tools/install/media_sync.py reads them from the
    # private repo with the read-only key in state/media-key, and fetches only the files that changed.
    if [ ! -s "$STATE/media-key" ]; then
        [ -d "$APP/machines/$GAME/clips" ] || say "No media key yet: the TV screen stays dark and the game is silent."
        return 0
    fi
    "$PY" "$APP/tools/install/media_sync.py" --app "$APP" --state "$STATE" --game "$GAME" --repo "$MEDIA" \
        2>&1 | while IFS= read -r line; do say "$line"; done
    return 0
}

import_art() {
    # Godot needs two passes over a project it has never seen before its add-on loads cleanly.
    # The game's start does one, so the first install does one here.
    local project="$APP/machines/$GAME"
    [ -d "$project/.godot/imported" ] && return 0
    say "Getting the game's pictures ready..."
    "$GODOT_BIN" --headless --import --path "$project" > "$STATE/import.log" 2>&1
    return 0
}

fast_board_on_usb() {
    # FAST's boards answer on USB as vendor 2e8a, products 103b to 103e (MPF's own list).
    local d
    for d in /sys/bus/usb/devices/*; do
        [ -f "$d/idVendor" ] || continue
        if [ "$(cat "$d/idVendor")" = "2e8a" ]; then
            case "$(cat "$d/idProduct")" in 103b|103c|103d|103e) return 0 ;; esac
        fi
    done
    return 1
}

STOPPED=""
if ! { update_code && install_tools && install_python && install_addon && sync_media && import_art; }; then
    say ""
    say "Stopped: ${STOPPED:-a step did not finish.}"
    if [ ! -x "$PY" ] || [ ! -x "$GODOT_BIN" ] || [ ! -d "$APP/machines/$GAME/addons/mpf-gmc" ]; then
        [ "$LAUNCH" = 1 ] && sleep 20        # the PC starts this again: leave the message up long enough to read
        exit 1
    fi
    say "Starting the version already here."
fi
rm -rf "$TMP"

if [ "$LAUNCH" = 0 ]; then say "Ready."; exit 0; fi

hardware="${JETSONS_HARDWARE:-auto}"
if [ "$hardware" = auto ]; then
    if fast_board_on_usb; then hardware=real
    else hardware=virtual; say "No FAST board found on USB: starting without the boards. A keyboard plays the game."; fi
fi
args=("$GAME" --fullscreen)
[ "$hardware" = real ] && args+=(--real)

say "Starting the game ($hardware hardware)."
export GODOT="$GODOT_BIN"
export PINBALL_KIOSK=1         # the service menu may update, join Wi-Fi and shut the PC down (core/pincore/system.py)
PINBALL_VERSION="$(read_state sha)"
export PINBALL_VERSION
cd "$APP" || exit 1
[ -f "$STATE/game.log" ] && mv -f "$STATE/game.log" "$STATE/game.log.1"
read -r -a kiosk <<< "${JETSONS_KIOSK:-cage -s --}"
exec "${kiosk[@]}" "$PY" tools/run.py "${args[@]}" > "$STATE/game.log" 2>&1
exit 1
}
