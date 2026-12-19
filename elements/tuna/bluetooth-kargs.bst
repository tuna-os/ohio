kind: manual
description: |
  `bluetooth.disable_ertm=0`, so BlueZ can set L2CAP_OPTIONS (the ERTM bit)
  on its profile listeners. A migrated machine can retain
  `bluetooth.disable_ertm=1` from an earlier deployment; with ERTM disabled
  in the kernel module, bluetoothd fails its L2CAP server sockets with
  EINVAL (avctp_server_socket and the OBEX/Message Notification/File
  Transfer profile listeners, tuna-os/ohio#168). `=0` is the kernel default,
  so this only changes machines carrying the legacy override; for a repeated
  module parameter the later kernel argument wins.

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
    cat > "%{install-root}/usr/lib/bootc/kargs.d/31-bluetooth.toml" <<'EOT'
    kargs = ["bluetooth.disable_ertm=0"]
    EOT
