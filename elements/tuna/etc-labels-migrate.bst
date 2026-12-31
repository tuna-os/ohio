kind: manual
description: |
  Remove the SELinux labels a system carried over into /etc, which make bootc's
  /etc merge keep every labelled file forever, and repair the unedited files
  that already went stale. See tuna-os/ohio#583.

sources:
- kind: local
  path: files/tuna/etc-labels-migrate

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
    install -Dm755 ohio-etc-labels-migrate \
            "%{install-root}/usr/libexec/ohio-etc-labels-migrate"
  - |
    install -Dm644 ohio-etc-labels-migrate.service \
            "%{install-root}%{indep-libdir}/systemd/system/ohio-etc-labels-migrate.service"
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/system/sysinit.target.wants"
    ln -sf ../ohio-etc-labels-migrate.service \
           "%{install-root}%{indep-libdir}/systemd/system/sysinit.target.wants/ohio-etc-labels-migrate.service"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-etc-labels-migrate.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-etc-labels-migrate.preset" <<'PRESET'
    enable ohio-etc-labels-migrate.service
    PRESET
