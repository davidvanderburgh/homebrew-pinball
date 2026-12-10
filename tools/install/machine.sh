#!/usr/bin/env bash
# Turn a fresh Debian PC into the Jetsons machine's own PC. Run once, as root:
#
#   wget https://raw.githubusercontent.com/davidvanderburgh/homebrew-pinball/main/tools/install/machine.sh
#   bash machine.sh
#
# After it, the PC boots straight into the game, full-screen, with no desktop and no login:
#   - a user "jetsons" owns /opt/jetsons, where update.sh keeps the game, Python and Godot;
#   - the service jetsons.service runs update.sh on the first screen at every start. It brings the
#     game up to date (or starts what is here when there is no network), then shows it through cage,
#     a compositor that does one thing: one program, full-screen. If the game ends it starts again;
#   - the FAST boards' serial ports are open to that user, sound goes through PipeWire, the screen
#     never blanks, and the PC's power button shuts down cleanly;
#   - the game's service menu may join a Wi-Fi network and restart or shut down the PC.
# Safe to run again: it only brings each piece to the state written here. Run it again when David
# says the machine setup changed (sudo bash /opt/jetsons/app/tools/install/machine.sh).
#
# Written for Debian 13 on a 64-bit Intel or AMD PC. Debian 12 and Ubuntu 24.04 have the same packages.
#   --no-first-run   set the PC up but leave the first download of the game to the first boot
set -euo pipefail

REPO="davidvanderburgh/homebrew-pinball"
ROOT="/opt/jetsons"
USER_NAME="jetsons"
FIRST_RUN=1
[ "${1:-}" = "--no-first-run" ] && FIRST_RUN=0

[ "$(id -u)" = 0 ] || { echo "Run this as root: sudo bash machine.sh"; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo "This is for a 64-bit Intel or AMD PC."; exit 1; }
command -v apt-get >/dev/null || { echo "This is for Debian or Ubuntu."; exit 1; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing what the game needs from Debian..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
# cage and Xwayland put Godot on the screen; Mesa draws; PipeWire plays the sound; the rest are the
# libraries Godot opens as it starts and the tools update.sh uses.
apt-get install -y -q --no-install-recommends \
    ca-certificates curl unzip tar sudo rsync gdisk dosfstools e2fsprogs \
    network-manager polkitd \
    cage xwayland dbus-user-session libpam-systemd \
    libgl1 libegl1 libgles2 libgl1-mesa-dri libgbm1 \
    libx11-6 libxcursor1 libxinerama1 libxrandr2 libxi6 libxext6 libxrender1 libxkbcommon0 \
    libwayland-client0 libwayland-cursor0 libwayland-egl1 libfontconfig1 fontconfig libdbus-1-3 libudev1 \
    pipewire pipewire-pulse pipewire-alsa wireplumber libpulse0 alsa-utils
# Firmware for the PC's sound and graphics chips. It comes from Debian's non-free-firmware list,
# which not every install has switched on, so the setup goes on without it.
for pkg in firmware-sof-signed firmware-intel-graphics firmware-misc-nonfree; do
    apt-get install -y -q --no-install-recommends "$pkg" >/dev/null 2>&1 || true
done

echo "Making the jetsons user and $ROOT..."
id "$USER_NAME" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$USER_NAME"
for group in dialout video audio input render; do
    getent group "$group" >/dev/null && usermod -aG "$group" "$USER_NAME"
done
mkdir -p "$ROOT/state"
# update.sh, until the game's own copy is there (the starter below prefers that one, so it updates with the game)
if [ -f "$HERE/update.sh" ]; then
    cp "$HERE/update.sh" "$ROOT/update.sh"
else
    curl -fsSL -o "$ROOT/update.sh" "https://raw.githubusercontent.com/$REPO/main/tools/install/update.sh"
fi
cat > "$ROOT/start" <<'EOF'
#!/bin/sh
# Starts the Jetsons: brings the game up to date, then shows it. jetsons.service runs this.
cd /opt/jetsons || exit 1
script=/opt/jetsons/update.sh
[ -f app/tools/install/update.sh ] && script=app/tools/install/update.sh
exec bash "$script" --root /opt/jetsons "$@"
EOF
chmod +x "$ROOT/start"
chown -R "$USER_NAME:$USER_NAME" "$ROOT"

cat > /usr/local/bin/jetsons <<'EOF'
#!/bin/sh
# The machine's helper: "jetsons" alone lists what it does.
exec bash /opt/jetsons/app/tools/install/ctl.sh "$@"
EOF
chmod +x /usr/local/bin/jetsons

# The one command the game may run as root: copying a system that was started from a USB stick onto
# the PC's own drive. A root-owned copy, so the game's user cannot change what runs.
if [ -f "$HERE/install_to_disk.sh" ]; then
    install -m 755 -o root -g root "$HERE/install_to_disk.sh" /usr/local/sbin/jetsons-install
else
    curl -fsSL -o /usr/local/sbin/jetsons-install "https://raw.githubusercontent.com/$REPO/main/tools/install/install_to_disk.sh"
    chmod 755 /usr/local/sbin/jetsons-install
fi
echo "$USER_NAME ALL=(root) NOPASSWD: /usr/local/sbin/jetsons-install" > /etc/sudoers.d/jetsons
chmod 440 /etc/sudoers.d/jetsons

# The service menu joins Wi-Fi networks and restarts or shuts down the PC as the game's user.
mkdir -p /etc/polkit-1/rules.d
cat > /etc/polkit-1/rules.d/50-jetsons.rules <<'EOF2'
polkit.addRule(function(action, subject) {
    if (subject.user == "jetsons" && (action.id.indexOf("org.freedesktop.NetworkManager.") == 0 ||
            action.id.indexOf("org.freedesktop.login1.power-off") == 0 ||
            action.id.indexOf("org.freedesktop.login1.reboot") == 0)) {
        return polkit.Result.YES;
    }
});
EOF2
systemctl enable NetworkManager.service >/dev/null 2>&1 || true

echo "Opening the FAST boards' serial ports to the game..."
mkdir -p /etc/udev/rules.d
cat > /etc/udev/rules.d/60-fast-pinball.rules <<'EOF'
# FAST Pinball boards (Neuron, expansion, audio, display): the game's user may open their serial
# ports, and no modem tool may probe them.
SUBSYSTEM=="tty", ATTRS{idVendor}=="2e8a", ATTRS{idProduct}=="103[b-e]", GROUP="dialout", MODE="0660", ENV{ID_MM_DEVICE_IGNORE}="1"
EOF
udevadm control --reload 2>/dev/null && udevadm trigger --subsystem-match=tty 2>/dev/null || true

echo "Setting the PC to start the game at power-on..."
[ -f /etc/default/jetsons ] || cat > /etc/default/jetsons <<'EOF'
# auto: the FAST boards when one is on USB, else no boards and a keyboard plays.
# real: always the FAST boards.  virtual: never.
JETSONS_HARDWARE=auto
EOF
cat > /etc/systemd/system/jetsons.service <<EOF
[Unit]
Description=The Jetsons pinball
After=systemd-user-sessions.service plymouth-quit-wait.service getty@tty1.service sound.target
Conflicts=getty@tty1.service
StartLimitIntervalSec=0

[Service]
User=$USER_NAME
PAMName=login
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
TTYVTDisallocate=yes
StandardInput=tty-fail
StandardOutput=tty
StandardError=journal
UtmpIdentifier=tty1
UtmpMode=user
# with no graphics chip it can use (a virtual PC), draw in software and still come up
Environment=WLR_RENDERER_ALLOW_SOFTWARE=1
EnvironmentFile=-/etc/default/jetsons
ExecStart=$ROOT/start
Restart=always
RestartSec=3
# Ctrl+C to everything: MPF saves and closes its boards, the display closes.
KillSignal=SIGINT
TimeoutStopSec=15

[Install]
WantedBy=graphical.target
EOF
systemctl daemon-reload 2>/dev/null || true
systemctl enable jetsons.service >/dev/null
systemctl set-default graphical.target >/dev/null

# The power button shuts down cleanly, whatever is on the screen.
mkdir -p /etc/systemd/logind.conf.d
cat > /etc/systemd/logind.conf.d/jetsons.conf <<'EOF'
[Login]
HandlePowerKey=poweroff
HandlePowerKeyLongPress=poweroff
EOF
# The log on disk stays small.
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nSystemMaxUse=100M\n' > /etc/systemd/journald.conf.d/jetsons.conf

# A quiet, quick start; the text screen never blanks; a disk check after a power cut repairs by itself.
if [ -d /etc/default/grub.d ] || [ -f /etc/default/grub ]; then
    mkdir -p /etc/default/grub.d
    cat > /etc/default/grub.d/jetsons.cfg <<'EOF'
GRUB_TIMEOUT=1
GRUB_CMDLINE_LINUX_DEFAULT="quiet loglevel=3 consoleblank=0 fsck.mode=auto fsck.repair=yes"
EOF
    command -v update-grub >/dev/null && update-grub >/dev/null 2>&1 || true
fi

if [ ! -s "$ROOT/state/media-key" ] && [ -r /dev/tty ] && [ -t 1 ]; then
    echo
    echo "The cartoon clips and sounds need the media key David sent."
    echo "Paste it and press Enter. Or just press Enter to go on without it (add it later: jetsons key)."
    read -r -p "Media key: " key < /dev/tty || key=""
    key="$(printf '%s' "$key" | tr -d '[:space:]')"
    if [ -n "$key" ]; then
        (umask 077; printf '%s\n' "$key" > "$ROOT/state/media-key")
        chown "$USER_NAME:$USER_NAME" "$ROOT/state/media-key"
    fi
fi

if [ "$FIRST_RUN" = 1 ]; then
    echo
    echo "Downloading the game. This takes a few minutes the first time."
    if command -v runuser >/dev/null; then as_user=(runuser -u "$USER_NAME" --); else as_user=(sudo -u "$USER_NAME"); fi
    "${as_user[@]}" "$ROOT/start" --no-launch || {
        echo; echo "The download did not finish. The PC tries again each time it starts, or run: jetsons update"; }
fi

echo
echo "Done. Restart the PC (type: reboot) and it starts the game."
echo "In the PC's BIOS, set it to power on when mains power returns, so the machine's switch turns it on."
