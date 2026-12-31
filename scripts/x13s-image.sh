#!/usr/bin/env bash
# Make the ThinkPad X13s image from a stock arm64 Ohio image. Nothing from the
# image runs, so this works on any host that has podman, kmod, cpio, zstd and
# ukify.
# Run as root, or inside `podman unshare`.
#
# Usage: scripts/x13s-image.sh <base-image> <new-image>
set -euo pipefail

base=${1:?usage: $0 <base-image> <new-image>}
target=${2:?usage: $0 <base-image> <new-image>}
repo=$(cd "$(dirname "$0")/.." && pwd)
list=$repo/files/x13s/initramfs.list

# Without these there is no disk or no passphrase prompt.
required="nvme phy_qcom_qmp_pcie msm dispcc_sc8280xp panel_edp pwm_bl i2c_qcom_geni i2c_hid_of"

work=$(mktemp -d)
trap 'podman image unmount "$base" >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
podman image exists "$base" || podman pull -q --arch arm64 "$base" >/dev/null
root=$(podman image mount "$base")

kernels=("$root"/usr/lib/modules/*/initramfs.img)
[ "${#kernels[@]}" = 1 ] || { echo "expected one kernel, found ${#kernels[@]}" >&2; exit 1; }
kdir=${kernels[0]%/initramfs.img}
kver=${kdir##*/}

# full: the initramfs plus the additions, for depmod. add: only the additions.
mkdir -p "$work/full" "$work/add" "$work/context"
zstd -dcq "$kdir/initramfs.img" | (cd "$work/full" && cpio -idm --quiet --no-absolute-filenames)

add() {
    local path=$1
    mkdir -p "$work/add/$(dirname "$path")" "$work/full/$(dirname "$path")"
    cp -L --preserve=mode,timestamps "$root/$path" "$work/add/$path"
    cp -L --preserve=mode,timestamps "$root/$path" "$work/full/$path"
}

while read -r kind name; do
    case "$kind" in
        module)
            # Prints nothing but "builtin" lines for a built-in driver.
            deps=$(modprobe -d "$root" -S "$kver" --show-depends "$name") ||
                {
                    case " $required " in
                        *" $name "*) echo "no module $name in kernel $kver" >&2; exit 1 ;;
                    esac
                    echo "warning: no module $name in kernel $kver" >&2
                    continue
                }
            while read -r verb file _; do
                if [ "$verb" = insmod ]; then
                    file=${file#"$root"/}
                    add "usr/${file#usr/}"
                fi
            done <<<"$deps"
            ;;
        firmware)
            found=
            for suffix in "" .xz .zst; do
                if [ -e "$root/usr/lib/firmware/$name$suffix" ]; then
                    add "usr/lib/firmware/$name$suffix"
                    found=1
                fi
            done
            [ -n "$found" ] || { echo "no firmware $name" >&2; exit 1; }
            ;;
    esac
done < <(grep -v '^#' "$list")

[ -e "$work/full/lib" ] || ln -s usr/lib "$work/full/lib"
for file in modules.order modules.builtin modules.builtin.modinfo; do
    cp "$kdir/$file" "$work/full/usr/lib/modules/$kver/"
done
depmod -b "$work/full" "$kver"
mkdir -p "$work/add/usr/lib/modules/$kver"
cp "$work/full/usr/lib/modules/$kver"/modules.* "$work/add/usr/lib/modules/$kver/"

# The kernel unpacks concatenated archives in order, so later files win.
cp "$repo"/files/x13s/{ov5675.yaml,x13s-camera.conf,bt-address.py,x13s-bt-address.service,90-x13s-wifi.conf,*.rules} \
    "$work/context/"
# systemd ignores a unit in .wants that is not a link. COPY keeps links only inside a directory.
mkdir "$work/context/wants"
ln -s ../x13s-bt-address.service "$work/context/wants/x13s-bt-address.service"
cp "$kdir/initramfs.img" "$work/context/initramfs.img"
(cd "$work/add" && find usr | LC_ALL=C sort | cpio -o -H newc -R 0:0 --quiet) |
    zstd -q -19 >>"$work/context/initramfs.img"

# Wrap the kernel in systemd-stub with the X13s device tree (.dtbauto), as
# tuna-os/tunaOS does for marlin:gnome-x13s. The stub picks the tree by the
# machine's hardware ID, so the live ISO, the installed system and every upgrade
# load it with no dtb= argument and no file on the ESP. Other machines, QEMU
# included, keep their firmware's tables.
dtb=$kdir/dtbs/qcom/sc8280xp-lenovo-thinkpad-x13s.dtb
stub=$root/usr/lib/systemd/boot/efi/linuxaa64.efi.stub
[ -f "$stub" ] || stub=/usr/lib/systemd/boot/efi/linuxaa64.efi.stub
hwids=$root/usr/lib/systemd/boot/hwids/aa64
[ -d "$hwids" ] || hwids=/usr/lib/systemd/boot/hwids/aa64
for path in "$dtb" "$stub" "$hwids"; do
    [ -e "$path" ] || { echo "missing $path" >&2; exit 1; }
done
ukify build --linux="$kdir/vmlinuz" --devicetree-auto="$dtb" --hwids="$hwids" \
    --stub="$stub" --uname="$kver" --output="$work/context/vmlinuz"
# Without an X13s entry in the table the stub would never pick the tree.
python3 - "$work/context/vmlinuz" <<'PY'
import sys, pefile
sections = {s.Name.rstrip(b"\0"): s.get_data() for s in pefile.PE(sys.argv[1], fast_load=True).sections}
assert b".dtbauto" in sections, "no .dtbauto section"
assert b"lenovo,thinkpad-x13s" in sections.get(b".hwids", b""), "no X13s entry in .hwids"
PY

printf 'kargs = ["arm64.nopauth", "clk_ignore_unused", "pd_ignore_unused", "systemd.tpm2_wait=0", "systemd.mask=tqftpserv-populate-readwrite.service"]\n' \
    >"$work/context/10-x13s.toml"
cat >"$work/context/Containerfile" <<EOT
FROM $base
COPY initramfs.img /usr/lib/modules/$kver/initramfs.img
COPY vmlinuz /usr/lib/modules/$kver/vmlinuz
COPY 10-x13s.toml /usr/lib/bootc/kargs.d/10-x13s.toml
# Colour matrix for the front camera (from tihonove/x13s-camera-tuning, CC0).
COPY ov5675.yaml /usr/share/libcamera/ipa/softisp/ov5675.yaml
COPY x13s-camera.conf /usr/lib/modules-load.d/x13s-camera.conf
COPY *.rules /usr/lib/udev/rules.d/
COPY 90-x13s-wifi.conf /usr/lib/NetworkManager/conf.d/90-x13s-wifi.conf
# The Bluetooth controller stays hidden until it is given an address.
COPY bt-address.py /usr/libexec/x13s-bt-address
COPY x13s-bt-address.service /usr/lib/systemd/system/x13s-bt-address.service
COPY wants/ /usr/lib/systemd/system/bluetooth.service.wants/
EOT
podman image unmount "$base" >/dev/null
podman build -q --pull=never --platform linux/arm64 -t "$target" "$work/context"
