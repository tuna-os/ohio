kind: manual
description: |
  Lets boot wait for the person at the LUKS passphrase prompt.
  systemd's 90 s default device timeout otherwise drops an encrypted boot to
  emergency mode while they are still typing:
  https://github.com/tuna-os/ohio/issues/491

  No `rd.` prefix: systemd has no initramfs-only variant of this option and
  ignores the prefixed name. Not `rootflags=`: fisherman replaces it in the
  installed boot entries.

  Trade-off: the setting applies to the initramfs and the booted system. A
  missing root device, or a missing /etc/fstab device without `nofail`, now
  waits forever instead of opening the emergency shell.

  Remove once the installers Ohio uses set an unlimited unlock wait for
  encrypted roots themselves.

  bootc applies the kernel arguments from /usr/lib/bootc/kargs.d/ on
  install, switch and upgrade.

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    install -d "%{install-root}/usr/lib/bootc/kargs.d"
    cat > "%{install-root}/usr/lib/bootc/kargs.d/30-unlock-wait.toml" <<'EOT'
    kargs = ["systemd.default_device_timeout_sec=infinity"]
    EOT
