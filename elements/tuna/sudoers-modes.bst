# Gives the sudo drop-ins the mode visudo expects at boot (tuna-os/ohio#591).
# A chmod at build time is lost: artifacts keep only the executable bit.
kind: manual

sources:
- kind: local
  path: files/tuna/sudoers-modes

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 ohio-sudoers.conf "%{install-root}%{indep-libdir}/tmpfiles.d/ohio-sudoers.conf"
