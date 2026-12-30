# Weekly TRIM (tuna-os/ohio#599). The image's util-linux has fstrim but not
# its units, so nothing trimmed on a schedule. These follow util-linux's own.
kind: manual

sources:
- kind: local
  path: files/tuna/fstrim

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 fstrim.service "%{install-root}%{indep-libdir}/systemd/system/fstrim.service"
  - install -Dm0644 fstrim.timer "%{install-root}%{indep-libdir}/systemd/system/fstrim.timer"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/timers.target.wants"
  - ln -s ../fstrim.timer "%{install-root}%{indep-libdir}/systemd/system/timers.target.wants/fstrim.timer"
