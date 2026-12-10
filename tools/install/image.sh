#!/usr/bin/env bash
# Build the machine PC's disk image: one file that holds Debian, the firmware, the kiosk setup,
# the game, Python, Godot and the clips. Run as root on Debian or Ubuntu (WSL works):
#
#   image.sh --out build/jetsons-machine.img [options]
#
#   --update                do not start over: open the image at --out and bring its game, clips, sounds and
#                           setup up to date. A minute or two, where a whole build takes five.
#   --media-key KEY         fetch the clips and sounds with this read-only key, and keep it in the image
#   --media-key-file FILE   the same, with the key read from a file
#   --media-from DIR        or copy them from a checkout's machines folder (DIR/jetsons/clips ...); no key is kept
#   --root-password WORD    the root password of the installed system (default: jetsons)
#   --wifi NAME PASSWORD    a Wi-Fi network the PC joins by itself
#   --code-tarball FILE     the game's code from this archive, not from GitHub's main (to try a change)
#   --size-mb N             size of the image (default 6000: it fits an 8 GB stick)
#   --no-compress           leave the .img as it is; otherwise FILE.xz is written beside it
#
# THE IMAGE HOLDS THE PRIVATE CLIPS AND, WITH --media-key, THE KEY. Share it privately. Never put it
# in the public repo or a release. build/ is not in git.
#
# What to do with it: write the .img.xz to a USB stick (Rufus or balenaEtcher), start the PC from
# the stick, and the game comes up from the stick. Then the service menu's System screen, or the
# command `jetsons install`, copies it onto the PC's own drive (install_to_disk.sh).
#
# How it is made: a GPT disk with an EFI partition and one ext4 partition; Debian 13 by
# debootstrap; the kernel, GRUB (signed, so Secure Boot may stay on), NetworkManager and the
# firmware for Intel and Realtek chips; then machine.sh and update.sh run inside it exactly as
# they do on a PC. The first start grows the last partition to fill the drive it is on.
set -euo pipefail

OUT=""; SIZE_MB=6000; MEDIA_KEY=""; MEDIA_FROM=""; ROOT_PASSWORD="jetsons"; WIFI_NAME=""; WIFI_PASSWORD=""
CODE_TARBALL=""; COMPRESS=1; UPDATE=0; SUITE=trixie; MIRROR="http://deb.debian.org/debian"
while [ $# -gt 0 ]; do
    case "$1" in
        --out) OUT="$2"; shift 2 ;;
        --size-mb) SIZE_MB="$2"; shift 2 ;;
        --media-key) MEDIA_KEY="$2"; shift 2 ;;
        --media-from) MEDIA_FROM="$2"; shift 2 ;;
        --root-password) ROOT_PASSWORD="$2"; shift 2 ;;
        --wifi) WIFI_NAME="$2"; WIFI_PASSWORD="$3"; shift 3 ;;
        --code-tarball) CODE_TARBALL="$2"; shift 2 ;;
        --no-compress) COMPRESS=0; shift ;;
        --update) UPDATE=1; shift ;;
        --media-key-file) MEDIA_KEY="$(tr -d '[:space:]' < "$2")"; shift 2 ;;
        *) sed -n '2,19p' "$0"; exit 2 ;;
    esac
done
[ -n "$OUT" ] || { sed -n '2,19p' "$0"; exit 2; }
[ "$(id -u)" = 0 ] || { echo "Run this as root."; exit 1; }
for tool in debootstrap sgdisk mkfs.vfat mkfs.ext4 losetup xz; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. On Debian: apt install debootstrap gdisk dosfstools e2fsprogs xz-utils"; exit 1; }
done
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$(dirname "$OUT")"
OUT="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"
MNT="$(mktemp -d /tmp/jetsons-image.XXXXXX)"
ESP_LOOP=""; ROOT_LOOP=""

cleanup() {
    set +e
    for part in dev/pts dev proc sys run boot/efi ""; do mountpoint -q "$MNT/$part" && umount "$MNT/$part"; done
    [ -n "$ROOT_LOOP" ] && losetup -d "$ROOT_LOOP"
    [ -n "$ESP_LOOP" ] && losetup -d "$ESP_LOOP"
    rmdir "$MNT" 2>/dev/null
}
trap cleanup EXIT
say() { echo "== $*"; }
inside() { chroot "$MNT" /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
           HOME=/root DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 "$@"; }

# each partition as a loop device of its own, by where it starts: works where loop devices show no partitions
part() { sgdisk -i "$1" "$OUT" | awk -v want="$2" '$0 ~ want { print $3 }'; }
attach() {
    local esp_at esp_size root_at root_size
    esp_at=$(( $(part 1 "First sector") * 512 )); esp_size=$(( $(part 1 "Partition size") * 512 ))
    root_at=$(( $(part 2 "First sector") * 512 )); root_size=$(( $(part 2 "Partition size") * 512 ))
    ESP_LOOP="$(losetup --find --show --offset "$esp_at" --sizelimit "$esp_size" "$OUT")"
    ROOT_LOOP="$(losetup --find --show --offset "$root_at" --sizelimit "$root_size" "$OUT")"
}
enter() {       # make the mounted system one that commands can run in, with this PC's network
    mkdir -p "$MNT/boot/efi"
    mount "$ESP_LOOP" "$MNT/boot/efi"
    for part in dev dev/pts proc sys; do mount --bind "/$part" "$MNT/$part"; done
    mount -t tmpfs tmpfs "$MNT/run"
    rm -f "$MNT/etc/resolv.conf"
    cp /etc/resolv.conf "$MNT/etc/resolv.conf"
    printf '#!/bin/sh\nexit 101\n' > "$MNT/usr/sbin/policy-rc.d"; chmod +x "$MNT/usr/sbin/policy-rc.d"    # no service starts in here
}
finish() {      # tidy, close the image, compress it
    say "Tidying"
    inside apt-get clean
    rm -f "$MNT/usr/sbin/policy-rc.d" "$MNT/etc/resolv.conf"
    ln -sf /run/NetworkManager/resolv.conf "$MNT/etc/resolv.conf"
    rm -rf "$MNT"/var/lib/apt/lists/* "$MNT"/tmp/* "$MNT"/var/tmp/* "$MNT/root/.bash_history" "$MNT/opt/jetsons/uv-cache"
    local used version
    used="$(df -h --output=used "$MNT" | tail -1 | tr -d ' ')"
    version="$(cut -c1-7 "$MNT/opt/jetsons/state/sha" 2>/dev/null || true)"
    fstrim "$MNT" 2>/dev/null || true
    cleanup
    trap - EXIT
    say "$OUT: version $version, $used used"
    if [ "$COMPRESS" = 1 ]; then
        say "Compressing"
        xz -T0 -3 -k -f "$OUT"
        sha256sum "$OUT.xz" | sed "s|  .*/|  |" > "$OUT.xz.sha256"
        say "Done: $(du -h "$OUT.xz" | cut -f1) compressed"
    fi
}

if [ "$UPDATE" = 1 ]; then
    [ -f "$OUT" ] || { echo "There is no image at $OUT to update. Build one first."; exit 1; }
    say "Opening the image"
    attach
    mount "$ROOT_LOOP" "$MNT"
    enter
    if [ -n "$MEDIA_KEY" ]; then
        (umask 077; printf '%s\n' "$MEDIA_KEY" > "$MNT/opt/jetsons/state/media-key")
        inside chown jetsons:jetsons /opt/jetsons/state/media-key
    fi
    say "The newest game, clips and sounds"
    inside runuser -u jetsons -- /opt/jetsons/start --no-launch
    say "The PC's setup, from the newest machine.sh"
    inside bash /opt/jetsons/app/tools/install/machine.sh --no-first-run > "$MNT/tmp/setup.log" 2>&1 \
        || { tail -20 "$MNT/tmp/setup.log"; exit 1; }
    finish
    exit 0
fi

say "The disk: ${SIZE_MB} MB, an EFI partition and the system"
rm -f "$OUT"
truncate -s "${SIZE_MB}M" "$OUT"
sgdisk -n1:1MiB:+512MiB -t1:ef00 -c1:EFI -n2:0:0 -t2:8300 -c2:jetsons "$OUT" >/dev/null
attach
mkfs.vfat -F32 -n EFI "$ESP_LOOP" >/dev/null
mkfs.ext4 -qF -L jetsons "$ROOT_LOOP"
ROOT_UUID="$(blkid -s UUID -o value "$ROOT_LOOP")"; ESP_UUID="$(blkid -s UUID -o value "$ESP_LOOP")"
mount "$ROOT_LOOP" "$MNT"

say "Debian $SUITE"
debootstrap --arch=amd64 --components=main,non-free-firmware \
    --include=systemd-sysv,dbus,ca-certificates,curl,wget,sudo,locales "$SUITE" "$MNT" "$MIRROR" >/dev/null
enter
cat > "$MNT/etc/apt/sources.list" <<EOF
deb $MIRROR $SUITE main non-free-firmware
deb $MIRROR $SUITE-updates main non-free-firmware
deb http://security.debian.org/debian-security $SUITE-security main non-free-firmware
EOF
cat > "$MNT/etc/fstab" <<EOF
UUID=$ROOT_UUID  /          ext4  errors=remount-ro,noatime  0  1
UUID=$ESP_UUID  /boot/efi  vfat  umask=0077                 0  2
EOF
echo jetsons > "$MNT/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 jetsons\n' > "$MNT/etc/hosts"

say "The kernel, the boot loader, the network and the firmware"
inside apt-get update -q >/dev/null
inside apt-get install -y -q --no-install-recommends \
    linux-image-amd64 initramfs-tools grub-efi-amd64 grub-efi-amd64-signed shim-signed efibootmgr \
    network-manager wpasupplicant wireless-regdb iw openssh-server cloud-guest-utils gdisk parted \
    firmware-linux-free firmware-misc-nonfree firmware-intel-graphics firmware-intel-misc firmware-sof-signed \
    firmware-iwlwifi firmware-realtek firmware-atheros firmware-mediatek intel-microcode amd64-microcode \
    nano less zstd usbutils pciutils kbd console-setup >/dev/null
echo "root:$ROOT_PASSWORD" | inside chpasswd
mkdir -p "$MNT/etc/ssh/sshd_config.d"
echo "PermitRootLogin yes" > "$MNT/etc/ssh/sshd_config.d/jetsons.conf"       # a machine at home: root logs in with its password
rm -f "$MNT"/etc/ssh/ssh_host_*                                              # made anew on the first start
: > "$MNT/etc/machine-id"

# The first start on a drive: fill the drive, make this PC's own SSH keys.
cat > "$MNT/usr/local/sbin/jetsons-firstboot" <<'EOF'
#!/bin/sh
part="$(findmnt -no SOURCE /)"
disk="/dev/$(lsblk -no PKNAME "$part" | head -1)"
number="$(cat "/sys/class/block/$(basename "$part")/partition")"
sgdisk -e "$disk" >/dev/null 2>&1
growpart "$disk" "$number" >/dev/null 2>&1
resize2fs "$part" >/dev/null 2>&1
update-grub >/dev/null 2>&1
[ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A >/dev/null 2>&1
rm -f /etc/jetsons-firstboot
exit 0
EOF
chmod +x "$MNT/usr/local/sbin/jetsons-firstboot"
cat > "$MNT/etc/systemd/system/jetsons-firstboot.service" <<'EOF'
[Unit]
Description=Fill the drive and make this PC's keys (first start only)
ConditionPathExists=/etc/jetsons-firstboot
After=local-fs.target
Before=ssh.service jetsons.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/jetsons-firstboot

[Install]
WantedBy=multi-user.target
EOF
touch "$MNT/etc/jetsons-firstboot"
inside systemctl enable jetsons-firstboot.service ssh.service NetworkManager.service >/dev/null 2>&1

if [ -n "$WIFI_NAME" ]; then
    mkdir -p "$MNT/etc/NetworkManager/system-connections"
    cat > "$MNT/etc/NetworkManager/system-connections/wifi.nmconnection" <<EOF
[connection]
id=$WIFI_NAME
type=wifi

[wifi]
mode=infrastructure
ssid=$WIFI_NAME

[wifi-security]
key-mgmt=wpa-psk
psk=$WIFI_PASSWORD

[ipv4]
method=auto

[ipv6]
method=auto
EOF
    chmod 600 "$MNT/etc/NetworkManager/system-connections/wifi.nmconnection"
fi

say "The game: machine.sh and update.sh, as on a PC"
mkdir -p "$MNT/root/setup"
cp "$HERE/machine.sh" "$HERE/update.sh" "$HERE/install_to_disk.sh" "$MNT/root/setup/"
mkdir -p "$MNT/opt/jetsons/state"
if [ -n "$MEDIA_KEY" ]; then
    (umask 077; printf '%s\n' "$MEDIA_KEY" > "$MNT/opt/jetsons/state/media-key")
fi
extra=()
if [ -n "$CODE_TARBALL" ]; then
    cp "$CODE_TARBALL" "$MNT/root/setup/code.tar.gz"; chmod 644 "$MNT/root/setup/code.tar.gz"
    cp "$MNT/root/setup/code.tar.gz" "$MNT/tmp/code.tar.gz"; chmod 644 "$MNT/tmp/code.tar.gz"
    extra=(JETSONS_CODE_TARBALL=/tmp/code.tar.gz)
fi
inside env "${extra[@]}" bash /root/setup/machine.sh
[ -x "$MNT/opt/jetsons/app/.venv/bin/python" ] || { echo "The game did not install inside the image."; exit 1; }

if [ -n "$MEDIA_FROM" ]; then
    say "The clips and sounds from $MEDIA_FROM"
    for kind in clips sounds thumbs; do
        [ -d "$MEDIA_FROM/jetsons/$kind" ] && cp -r "$MEDIA_FROM/jetsons/$kind" "$MNT/opt/jetsons/app/machines/jetsons/"
    done
    # the list the updater keeps, so a key added later fetches only what has changed since
    inside /opt/jetsons/app/.venv/bin/python - <<'EOF'
import hashlib
from pathlib import Path
base = Path("/opt/jetsons/app/machines")
lines = []
for kind in ("clips", "sounds", "thumbs"):
    for path in sorted((base / "jetsons" / kind).rglob("*")):
        if path.is_file() and not path.name.endswith(".import"):
            data = path.read_bytes()
            lines.append("%s\t%s\n" % (hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), path.relative_to(base).as_posix()))
Path("/opt/jetsons/state/media-files.txt").write_text("".join(lines), encoding="utf-8")
print("%d media files" % len(lines))
EOF
    # Godot's own copies of the new pictures and sounds, made now and not on the first start
    inside runuser -u jetsons -- sh -c 'cd /opt/jetsons && godot/Godot_*.x86_64 --headless --import --path app/machines/jetsons >/dev/null 2>&1' || true
fi
inside chown -R jetsons:jetsons /opt/jetsons
rm -rf "$MNT/opt/jetsons/uv-cache" "$MNT/root/setup" "$MNT/tmp/code.tar.gz"

say "The boot loader"
inside grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --no-nvram > "$MNT/tmp/boot.log" 2>&1 \
    || { cat "$MNT/tmp/boot.log"; exit 1; }
inside update-initramfs -u > "$MNT/tmp/boot.log" 2>&1 || { cat "$MNT/tmp/boot.log"; exit 1; }
# GRUB's own menu writer cannot work here: it asks which disk the system is on, and during the build
# that is a file. So the first menu is written by hand, by the drive's UUID, and the first start on
# a real drive writes the usual one (jetsons-firstboot runs update-grub).
kernel="$(cd "$MNT/boot" && ls vmlinuz-* | sort -V | tail -1)"
initrd="initrd.img-${kernel#vmlinuz-}"
[ -f "$MNT/boot/$initrd" ] || { echo "No initrd for $kernel."; exit 1; }
cat > "$MNT/boot/grub/grub.cfg" <<GRUB
set timeout=1
search --no-floppy --fs-uuid --set=root $ROOT_UUID
menuentry "The Jetsons" {
    linux /boot/$kernel root=UUID=$ROOT_UUID ro quiet loglevel=3 consoleblank=0 fsck.mode=auto fsck.repair=yes
    initrd /boot/$initrd
}
GRUB

finish
