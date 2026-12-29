#!/usr/bin/env bash
# Make the ThinkPad X13s image from a stock arm64 Ohio image. Nothing from the
# image runs, so this works on any host that has podman, kmod, cpio and zstd.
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
cp "$repo/files/x13s/ov5675.yaml" "$work/context/ov5675.yaml"
cp "$kdir/initramfs.img" "$work/context/initramfs.img"
(cd "$work/add" && find usr | LC_ALL=C sort | cpio -o -H newc -R 0:0 --quiet) |
    zstd -q -19 >>"$work/context/initramfs.img"

printf 'kargs = ["arm64.nopauth", "clk_ignore_unused", "pd_ignore_unused"]\n' \
    >"$work/context/10-x13s.toml"
cat >"$work/context/Containerfile" <<EOT
FROM $base
COPY initramfs.img /usr/lib/modules/$kver/initramfs.img
COPY 10-x13s.toml /usr/lib/bootc/kargs.d/10-x13s.toml
# Colour matrix for the front camera (from tihonove/x13s-camera-tuning, CC0).
COPY ov5675.yaml /usr/share/libcamera/ipa/softisp/ov5675.yaml
EOT
podman image unmount "$base" >/dev/null
podman build -q --pull=never --platform linux/arm64 -t "$target" "$work/context"
