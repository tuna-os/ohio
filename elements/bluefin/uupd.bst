kind: manual

sources:
- kind: tar
  (?):
  - arch == "x86_64":
      url: github_files:ublue-os/uupd/releases/download/v1.5.10/uupd_Linux_x86_64.tar.gz
      ref: 40478a7d2fef3048981f90cc7b4617c681340b1cf390e7c74e86c44015393c27
  - arch == "aarch64":
      url: github_files:ublue-os/uupd/releases/download/v1.4.0/uupd_Linux_arm64.tar.gz
      ref: 90f493aceadc3ef1a5a5fecff6ce21873dfed13bdca5d5d684e7f97c077a6855
  base-dir: ""

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

# common ships /etc/uupd/config.json for the binary. Its uupd units are
# removed (common.bst): automatic updates are tuna/updates.bst, and only
# Gaming Mode's update page runs uupd (files/gaming-session/os-update).
runtime-depends:
- bluefin/common.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm755 -t "%{install-root}%{bindir}" uupd
  - |
    %{install-extra}
