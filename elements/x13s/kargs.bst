kind: manual
description: |
  Kernel arguments that the ThinkPad X13s (SC8280XP) needs, as postmarketOS
  sets them. They apply to every aarch64 install for now; arm64.nopauth turns
  off pointer authentication, so narrow this before arm64 leaves experimental.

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
    cat > "%{install-root}/usr/lib/bootc/kargs.d/32-x13s.toml" <<'EOT'
    match-architectures = ["aarch64"]
    kargs = ["clk_ignore_unused", "pd_ignore_unused", "arm64.nopauth"]
    EOT
