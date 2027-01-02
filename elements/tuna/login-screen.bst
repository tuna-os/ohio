kind: manual
description: |
  Reach a login screen after a switch from another desktop. A generator starts
  GDM when a carried-over /etc/systemd/system/display-manager.service names a
  login screen Ohio does not have, and a oneshot creates the greeter accounts
  the old /etc/passwd and /etc/group lack. The same repair as TunaOS images
  (tuna-os/tunaOS docs/DESKTOP-SWITCH.md).

sources:
- kind: local
  path: files/tuna/login-screen

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- gnome-build-meta.bst:core/gdm.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 ohio-login-screen "%{install-root}%{indep-libdir}/systemd/system-generators/ohio-login-screen"
  - install -Dm0755 ohio-login-screen-repair "%{install-root}%{prefix}/libexec/ohio-login-screen-repair"
  - install -Dm0644 ohio-login-screen.service "%{install-root}%{indep-libdir}/systemd/system/ohio-login-screen.service"
  # Enabled from /usr: /etc is what a switch carries over.
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/system/graphical.target.wants"
    ln -sf ../ohio-login-screen.service \
           "%{install-root}%{indep-libdir}/systemd/system/graphical.target.wants/ohio-login-screen.service"
  # The login screen this image ships, which the generator starts.
  - |
    install -d "%{install-root}%{prefix}/lib/tunaos"
    echo gdm.service >"%{install-root}%{prefix}/lib/tunaos/display-manager"
