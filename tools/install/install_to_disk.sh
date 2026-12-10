#!/usr/bin/env bash
# Copy this running system onto the PC's own drive, so it starts without the USB stick.
#
#   jetsons-install            say which drive it would use and ask before erasing it
#   jetsons-install --yes      do it without asking (the service menu asks on the screen first)
#   jetsons-install --list     only say which drive it would use
#   --stick-only               with any of those: do nothing unless this system was started from a USB stick
#   jetsons-install --disk /dev/nvme0n1     use this drive, not the one it would pick
#
# The machine image (tools/install/image.sh) is written to a USB stick and the PC is started from
# it. That already runs the game, which shows the PC, the screen and the sound work before
# anything on the PC is erased. This then makes the PC's own drive a copy of the stick: two
# partitions over the whole drive, every file, and a boot loader. Whatever was on the drive
# (Windows) is gone. machine.sh installs this as /usr/local/sbin/jetsons-install.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "Run this as root."; exit 1; }
YES=0; LIST=0; DISK=""; STICK_ONLY=0
while [ $# -gt 0 ]; do
    case "$1" in
        --yes) YES=1; shift ;;
        --list) LIST=1; shift ;;
        --stick-only) STICK_ONLY=1; shift ;;
        --disk) DISK="$2"; shift 2 ;;
        *) echo "usage: jetsons-install [--yes] [--list] [--disk /dev/...]"; exit 2 ;;
    esac
done

root_part="$(findmnt -no SOURCE /)"
from="/dev/$(lsblk -no PKNAME "$root_part" | head -1)"
if [ "$STICK_ONLY" = 1 ]; then
    case "$(lsblk -dno TRAN,RM "$from" | tr -s ' ')" in
        usb*|*" 1") ;;
        *) echo "This system is not running from a USB stick."; exit 3 ;;
    esac
fi
if [ -z "$DISK" ]; then
    # the PC's own drive: not the one we run from, not removable, 8 GB or more; an NVMe drive first, then the largest
    DISK="$(lsblk -dnbpo NAME,TYPE,RM,SIZE,TRAN | awk -v from="$from" \
        '$2 == "disk" && $1 != from && $3 == 0 && $4 >= 8e9 && $5 != "usb" { print ($1 ~ /nvme/ ? 1 : 0), $4, $1 }' \
        | sort -k1,1nr -k2,2nr | head -1 | cut -d' ' -f3)"
fi
[ -n "$DISK" ] && [ -b "$DISK" ] || { echo "No drive to install on was found."; exit 1; }
[ "$DISK" != "$from" ] || { echo "The system is already running from $DISK."; exit 1; }
echo "$DISK  $(lsblk -dno SIZE,MODEL "$DISK" | tr -s ' ')"
[ "$LIST" = 1 ] && exit 0

if [ "$YES" = 0 ]; then
    read -r -p "Everything on $DISK will be erased. Type yes to go on: " answer
    [ "$answer" = yes ] || { echo "Nothing was changed."; exit 1; }
fi

target=/mnt/jetsons-install
cleanup() {
    for part in dev/pts dev proc sys run boot/efi ""; do umount -q "$target/$part" 2>/dev/null || true; done
}
trap cleanup EXIT
cleanup

echo "Erasing $DISK..."
wipefs -aq "$DISK" || true
sgdisk --zap-all "$DISK" >/dev/null
sgdisk -n1:1MiB:+512MiB -t1:ef00 -c1:EFI -n2:0:0 -t2:8300 -c2:jetsons "$DISK" >/dev/null
partprobe "$DISK" 2>/dev/null || true
udevadm settle 2>/dev/null || sleep 2
mapfile -t parts < <(lsblk -lnpo NAME,TYPE "$DISK" | awk '$2 == "part" { print $1 }')
[ "${#parts[@]}" = 2 ] || { echo "The new partitions did not appear."; exit 1; }
mkfs.vfat -F32 -n EFI "${parts[0]}" >/dev/null
mkfs.ext4 -qF -L jetsons "${parts[1]}"

echo "Copying the system. This takes a few minutes..."
mkdir -p "$target"
mount "${parts[1]}" "$target"
mkdir -p "$target/boot/efi"
mount "${parts[0]}" "$target/boot/efi"
rsync -aHAXx --exclude='/tmp/*' --exclude='/var/tmp/*' --exclude='/var/cache/apt/archives/*.deb' \
    --exclude='/opt/jetsons/uv-cache' --exclude="$target" / "$target/"
rsync -a /boot/efi/ "$target/boot/efi/"

cat > "$target/etc/fstab" <<EOF
UUID=$(blkid -s UUID -o value "${parts[1]}")  /          ext4  errors=remount-ro,noatime  0  1
UUID=$(blkid -s UUID -o value "${parts[0]}")  /boot/efi  vfat  umask=0077                 0  2
EOF
rm -f "$target/etc/jetsons-firstboot"            # the copy already fills its drive

echo "Making the drive start the PC..."
for part in dev dev/pts proc sys run; do mount --bind "/$part" "$target/$part"; done
chroot "$target" grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --no-nvram >/dev/null 2>&1
chroot "$target" grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=jetsons >/dev/null 2>&1 || true
chroot "$target" update-initramfs -u >/dev/null 2>&1
chroot "$target" update-grub >/dev/null 2>&1
cleanup
trap - EXIT
sync
echo "Done. Shut the PC down, pull the USB stick out and start it again."
