kind: manual

# plymouthd.defaults selects the theme: tunaos.toml's branding.plymouth, rendered
# by scripts/render-branding.sh and, until tunaOS says so itself, changed to
# Ohio's own by branding/patches/plymouth-ohio-theme.patch. This element replaces
# GNOME OS's theme in the junction, so the initramfs carries the selection and
# the theme.
# The spinner watermark keeps Ohio's mark on a system that selects bgrt.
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
    - install -Dm644 -t "%{install-root}%{datadir}/plymouth/themes/ohio" ohio/*
    - "%{install-extra}"

public:
  bst:
    overlap-whitelist:
      - "%{datadir}/plymouth/plymouthd.defaults"
      - "%{datadir}/plymouth/themes/spinner/watermark.png"
