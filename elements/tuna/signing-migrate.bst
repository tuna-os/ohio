kind: manual
description: |
  Add the sigstoreSigned scopes for Ohio's repositories to an
  /etc/containers/policy.json that an image switch or upgrade carried over
  without them. See tuna-os/ohio#579.

sources:
- kind: local
  path: files/tuna/signing-migrate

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
    install -Dm755 ohio-signing-migrate \
            "%{install-root}/usr/libexec/ohio-signing-migrate"
  - |
    install -Dm644 ohio-signing-migrate.service \
            "%{install-root}%{indep-libdir}/systemd/system/ohio-signing-migrate.service"
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
    ln -sf ../ohio-signing-migrate.service \
           "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-signing-migrate.service"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-signing-migrate.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-signing-migrate.preset" <<'PRESET'
    enable ohio-signing-migrate.service
    PRESET
