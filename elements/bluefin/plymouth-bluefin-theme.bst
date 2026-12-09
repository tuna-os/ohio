kind: manual

# plymouthd.defaults selects tunaos.toml's branding.plymouth (bgrt), rendered
# by scripts/render-branding.sh; this element replaces GNOME OS's theme in the
# junction, so the initramfs carries the selection and the watermark.
sources:
  - kind: local
    path: files/plymouth
  - kind: local
    path: files/branding/generated/rootfs/usr/share/plymouth/plymouthd.defaults

runtime-depends:
  - gnome-build-meta.bst:core-deps/plymouth.bst

build-depends:
  - core/sandbox-tools.bst
  - freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
    - install -Dm644 -t "%{install-root}%{datadir}/pixmaps" ohio-boot-logo.png
    - install -Dm644 plymouthd.defaults "%{install-root}%{datadir}/plymouth/plymouthd.defaults"
    - install -Dm644 ohio-boot-logo.png "%{install-root}%{datadir}/plymouth/themes/spinner/watermark.png"
    - "%{install-extra}"

public:
  bst:
    overlap-whitelist:
      - "%{datadir}/plymouth/plymouthd.defaults"
      - "%{datadir}/plymouth/themes/spinner/watermark.png"
