#!/usr/bin/env bash
# The machine PC's helper command. machine.sh installs it as "jetsons". Most of it needs root.
set -u
ROOT=/opt/jetsons
USER_NAME=jetsons

usage() {
    cat <<'EOF'
jetsons update            close the game, fetch the newest version and media, start again
jetsons stop | start      stop the game (it stays stopped until start or a restart of the PC)
jetsons status            is it running, and which version
jetsons log               what the last start and the game wrote
jetsons key               enter the media key for the clips and sounds
jetsons hardware <mode>   auto (FAST boards when plugged in), real (always) or virtual (never)
jetsons wifi              list the Wi-Fi networks; "jetsons wifi <name> <password>" joins one
jetsons install           copy a system started from a USB stick onto this PC's own drive
jetsons sound             list the sound outputs; "jetsons sound <number>" picks one
jetsons volume <0-100>    set the volume
EOF
}

need_root() { [ "$(id -u)" = 0 ] || { echo "Log in as root for this (or: sudo jetsons $*)"; exit 1; }; }
as_game() {     # a command inside the game user's session, where the sound system runs
    local uid; uid="$(id -u "$USER_NAME")"
    runuser -u "$USER_NAME" -- env XDG_RUNTIME_DIR="/run/user/$uid" "$@"
}

case "${1:-}" in
    update)  need_root "$@"; systemctl restart jetsons; echo "Updating. The game is back in a minute." ;;
    stop)    need_root "$@"; systemctl stop jetsons ;;
    start)   need_root "$@"; systemctl start jetsons ;;
    status)
        systemctl is-active jetsons
        echo "version $(cut -c1-7 "$ROOT/state/sha" 2>/dev/null || echo none)" ;;
    log)
        tail -n 30 "$ROOT/state/update.log" 2>/dev/null
        echo "----- the game -----"
        tail -n "${2:-60}" "$ROOT/state/game.log" 2>/dev/null ;;
    key)
        need_root "$@"
        read -r -p "Media key: " key
        key="$(printf '%s' "$key" | tr -d '[:space:]')"
        [ -n "$key" ] || { echo "No key entered."; exit 1; }
        (umask 077; printf '%s\n' "$key" > "$ROOT/state/media-key")
        chown "$USER_NAME:$USER_NAME" "$ROOT/state/media-key"
        rm -f "$ROOT/state/media-tree"
        systemctl restart jetsons
        echo "Saved. The game restarts and downloads the clips and sounds first." ;;
    hardware)
        need_root "$@"
        case "${2:-}" in auto|real|virtual) ;; *) echo "jetsons hardware auto|real|virtual"; exit 1 ;; esac
        echo "JETSONS_HARDWARE=$2" > /etc/default/jetsons
        systemctl restart jetsons ;;
    wifi)
        need_root "$@"
        if [ -n "${2:-}" ]; then
            if [ -n "${3:-}" ]; then nmcli device wifi connect "$2" password "$3"; else nmcli device wifi connect "$2"; fi
        else
            nmcli device wifi list --rescan yes
        fi ;;
    install) need_root "$@"; shift; exec /usr/local/sbin/jetsons-install "$@" ;;
    sound)
        need_root "$@"
        if [ -n "${2:-}" ]; then as_game wpctl set-default "$2"; else as_game wpctl status; fi ;;
    volume)
        need_root "$@"
        as_game wpctl set-volume @DEFAULT_AUDIO_SINK@ "${2:?jetsons volume <0-100>}%" ;;
    *) usage ;;
esac
