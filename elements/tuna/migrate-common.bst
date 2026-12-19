kind: manual
description: |
  Shared Python modules for Ohio's boot-time /etc migrations: the
  backup/rollback framework (ohio_etc_migrate) and the PAM service-file parser
  (ohio_pam). One owner for each rule; ohio-pam-migrate,
  ohio-pam-keyring-migrate and ohio-nvidia-migrate import them. See
  tuna-os/ohio#250.

sources:
- kind: local
  path: files/tuna/migrate-common

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:components/python3.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm644 ohio_etc_migrate.py \
            "%{install-root}/usr/lib/ohio/python/ohio_etc_migrate.py"
  - |
    install -Dm644 ohio_pam.py \
            "%{install-root}/usr/lib/ohio/python/ohio_pam.py"
