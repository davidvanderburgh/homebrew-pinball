#!/usr/bin/env bash
# Get a Debian ready to run image.sh: the tools it needs, installed once. tools/image.py runs
# this in its build Linux before every build; when everything is there it does nothing.
set -e
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive
missing=0
for tool in debootstrap sgdisk mkfs.vfat mkfs.ext4 xz curl losetup; do
    command -v "$tool" >/dev/null || missing=1
done
if [ "$missing" = 1 ]; then
    echo "== Installing the build tools"
    apt-get update -q >/dev/null
    apt-get install -y -q --no-install-recommends debootstrap gdisk dosfstools e2fsprogs xz-utils curl ca-certificates \
        util-linux fdisk >/dev/null
fi
# Windows folders on the PATH make every command lookup slow, and a build makes thousands
if ! grep -qs appendWindowsPath /etc/wsl.conf; then
    printf '[interop]\nappendWindowsPath=false\n' >> /etc/wsl.conf
fi
mkdir -p /root/build
