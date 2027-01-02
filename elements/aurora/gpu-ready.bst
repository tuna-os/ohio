kind: manual
description: |
  Aurora's aurora-gpu-ready (aarch64 only): the Apple GPU driver loads ahead of
  the udev coldplug queue, and the login screen and the end of the splash wait,
  at most 25 s, for its render node. It does nothing on a machine without an
  Apple GPU.

# The script and its unit are aurora-silicon/aurora-platform's, unchanged. The
# drop-ins in files/aurora/gpu-ready are Ohio's: GDM instead of Aurora's
# first-boot gate, and the firmware unit's name.

build-depends:
- core/sandbox-tools.bst

runtime-depends:
- freedesktop-sdk.bst:bootstrap/bash.bst
- freedesktop-sdk.bst:bootstrap/coreutils.bst
- freedesktop-sdk.bst:components/kmod.bst

variables:
  strip-binaries: ''
  systemdsystemdir: '%{indep-libdir}/systemd/system'

config:
  install-commands:
  - |
    install -Dm755 aurora-platform/libexec/aurora-gpu-ready "%{install-root}%{indep-libdir}/aurora/aurora-gpu-ready"
    install -Dm644 aurora-platform/systemd/aurora-gpu-ready.service "%{install-root}%{systemdsystemdir}/aurora-gpu-ready.service"
    install -Dm644 aurora-platform/LICENSE "%{install-root}%{project_licensedir}/aurora-gpu-ready/LICENSE"

  - |
    install -Dm644 firmware.conf "%{install-root}%{systemdsystemdir}/aurora-gpu-ready.service.d/10-ohio-firmware.conf"
    install -Dm644 gdm.conf "%{install-root}%{systemdsystemdir}/gdm.service.d/10-aurora-gpu-ready.conf"
    install -Dm644 plymouth-quit.conf "%{install-root}%{systemdsystemdir}/plymouth-quit.service.d/10-aurora-gpu-ready.conf"
    mkdir -p "%{install-root}%{systemdsystemdir}/graphical.target.wants"
    ln -s ../aurora-gpu-ready.service "%{install-root}%{systemdsystemdir}/graphical.target.wants/"

sources:
- kind: tar
  url: github_files:aurora-silicon/aurora-platform/archive/db67f0f98d17b2e26beeca008a277bd49693c23c.tar.gz
  directory: aurora-platform
  ref: 74d7b79021cefb4291fc12f4c2276fbb7352a70114b067be26eb7e506c2d8b04
- kind: local
  path: files/aurora/gpu-ready
