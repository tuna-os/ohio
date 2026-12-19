kind: manual
description: |
  Detect incompatible PAM configuration retained across image switches and
  surgically migrate stale pam_lastlog.so session references while preserving
  local authorization policy, recovery access, and rollback. See
  tuna-os/ohio#166.

sources:
- kind: local
  path: files/tuna/pam-migrate

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- tuna/migrate-common.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm755 ohio-pam-migrate \
            "%{install-root}/usr/libexec/ohio-pam-migrate"
  - |
    install -Dm644 ohio-pam-migrate.service \
            "%{install-root}%{indep-libdir}/systemd/system/ohio-pam-migrate.service"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-pam-migrate.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-pam-migrate.preset" <<'PRESET'
    enable ohio-pam-migrate.service
    PRESET
