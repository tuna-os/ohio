kind: manual
description: |
  The `splash` kernel argument, so Plymouth draws its theme at boot and at
  the LUKS passphrase prompt (TunaOS variants all set it). Never `quiet`:
  CI's serial-console boot assertions need the boot text. That is why
  bluefin/deps.bst leaves out Dakota's bluefin/boot-splash-kargs.bst.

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
    cat > "%{install-root}/usr/lib/bootc/kargs.d/30-splash.toml" <<'EOT'
    kargs = ["splash"]
    EOT
