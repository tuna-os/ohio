kind: import
description: |
  The generate-initramfs module for the ThinkPad X13s. Staged only into the
  initramfs build (x13s/initramfs-deps.bst), not into the image.

config:
  target: '%{datadir}/generate-initramfs/modules/60-x13s'

sources:
- kind: local
  path: files/x13s/initramfs
