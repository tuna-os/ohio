kind: manual
description: |
  Detect obsolete pam_gnome_keyring.so references retained across image
  switches and surgically remove non-enforcing rules when pam_oo7.so is
  already active in the same facility, preserving local PAM policy and
  checksummed rollback. See tuna-os/ohio#190.

sources:
- kind: local
  path: files/tuna/pam-keyring-migrate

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
  - install -Dm0755 ohio-pam-keyring-migrate "%{install-root}%{prefix}/libexec/ohio-pam-keyring-migrate"
  - install -Dm0644 ohio-pam-keyring-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-pam-keyring-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
  - ln -sf ../ohio-pam-keyring-migrate.service "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-pam-keyring-migrate.service"
  - install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-pam-keyring-migrate.preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-pam-keyring-migrate.preset" <<'PRESET'
    enable ohio-pam-keyring-migrate.service
    PRESET
