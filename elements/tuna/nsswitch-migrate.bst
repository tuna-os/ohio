kind: manual
description: |
  Replace an /etc/nsswitch.conf that is still systemd's stock file with Ohio's,
  so other machines' .local names and SSSD users resolve.
  See tuna-os/ohio#594.

sources:
- kind: local
  path: files/tuna/nsswitch-migrate

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
# Installs the /usr/share/ohio/nsswitch.conf that the migration copies.
- bluefin/nsswitch-sss.bst
- freedesktop-sdk.bst:components/python3.bst
- tuna/migrate-common.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm755 ohio-nsswitch-migrate \
            "%{install-root}/usr/libexec/ohio-nsswitch-migrate"
  - |
    install -Dm644 ohio-nsswitch-migrate.service \
            "%{install-root}%{indep-libdir}/systemd/system/ohio-nsswitch-migrate.service"
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
    ln -sf ../ohio-nsswitch-migrate.service \
           "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-nsswitch-migrate.service"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-nsswitch-migrate.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-nsswitch-migrate.preset" <<'PRESET'
    enable ohio-nsswitch-migrate.service
    PRESET
