#!/usr/bin/env bash
# Make a raw disk image of ohio-x13s to write to a USB stick. It is an
# installed system, not an installer: the computer boots from the stick and
# leaves the internal disk alone. Run as root.
#
# Usage: scripts/x13s-usb.sh <image> <output.raw>
set -euo pipefail

image=${1:?usage: $0 <image> <output.raw>}
out=$(realpath -m "${2:?usage: $0 <image> <output.raw>}")
# Empty skips the device tree, to try this script on another architecture.
dtb=${DTB-qcom/sc8280xp-lenovo-thinkpad-x13s.dtb}
size=${SIZE:-28G}

kargs=(--karg splash --karg quiet --karg systemd.firstboot=no)
# The kernel loads the device tree named by dtb= from its own partition. This
# works only with Secure Boot off.
[ -z "$dtb" ] || kargs+=(--karg "dtb=\\dtbs\\${dtb##*/}")

rm -f "$out"
truncate -s "$size" "$out"
# bootc reads partition types from the udev database right after it creates
# the partitions. A loop device's new partitions are not in it yet, so keep
# refreshing it while bootc runs.
(while :; do udevadm trigger --subsystem-match=block --action=change 2>/dev/null; udevadm settle -t 2 2>/dev/null; sleep 0.3; done) &
refresher=$!
trap 'kill $refresher 2>/dev/null || true' EXIT
podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t \
    -v /var/lib/containers:/var/lib/containers -v /dev:/dev -v /run/udev:/run/udev \
    -v "$(dirname "$out"):/data" "$image" \
    bootc install to-disk --via-loopback "/data/${out##*/}" --wipe --generic-image \
    --filesystem btrfs --composefs-backend --bootloader systemd "${kargs[@]}"
kill "$refresher" 2>/dev/null || true

work=$(mktemp -d)
loop=
cleanup() {
    kill "$refresher" 2>/dev/null || true
    umount "$work" 2>/dev/null || true
    [ -z "$loop" ] || losetup -d "$loop"
    rmdir "$work"
    [ -z "$dtb" ] || podman image unmount "$image" >/dev/null 2>&1 || true
}
trap cleanup EXIT
loop=$(losetup -fP --show "$out")
udevadm settle
esp=
for part in "$loop"p*; do
    if [ "$(blkid -o value -s TYPE "$part")" = vfat ]; then esp=$part; fi
done
[ -n "$esp" ] || { echo "no EFI system partition in the image" >&2; exit 1; }
mount "$esp" "$work"

compgen -G "$work/EFI/Linux/bootc_composefs-*/vmlinuz" >/dev/null ||
    { echo "the kernel is not on the EFI system partition, so dtb= cannot work" >&2; exit 1; }
compgen -G "$work/EFI/BOOT/BOOT*.EFI" >/dev/null ||
    { echo "no removable-media loader: the stick would not start" >&2; exit 1; }
if [ -n "$dtb" ]; then
    root=$(podman image mount "$image")
    files=("$root"/usr/lib/modules/*/dtbs/"$dtb")
    [ -f "${files[0]}" ] || { echo "the image has no $dtb" >&2; exit 1; }
    install -D "${files[0]}" "$work/dtbs/${dtb##*/}"
fi
grep -h '^options' "$work"/loader/entries/*.conf
df -h "$work" | tail -1
