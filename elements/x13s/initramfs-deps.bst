kind: stack
description: |
  gnome-build-meta's oci/initramfs/deps.bst plus the X13s generate-initramfs
  module. Used in aarch64 builds (elements/gnome-build-meta.bst). Keep the list
  in step with gnome-build-meta and aurora/initramfs-deps.bst at each bump.

depends:
- gnome-build-meta.bst:freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/btrfs-progs.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/cpio.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/dbus.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/fuse3.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/gzip.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/linux-firmware.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/shadow.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/systemd.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/tpm2-tss.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/tpm2-tools.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/tzdata.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/util-linux.bst
- gnome-build-meta.bst:freedesktop-sdk.bst:components/wireless-regdb-bin.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/zram-generator.bst
- gnome-build-meta.bst:gnomeos-deps/plymouth-gnome-theme.bst
- gnome-build-meta.bst:gnomeos-deps/udev-hide-usr.bst
- gnome-build-meta.bst:gnomeos/initramfs/signed-modules.bst
- gnome-build-meta.bst:oci/integration/os-release.bst
- gnome-build-meta.bst:gnomeos-deps/bootc.bst
- gnome-build-meta.bst:oci/integration/lvm2-enable-activation.bst
- x13s/initramfs-module.bst
