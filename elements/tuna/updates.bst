# Automatic updates, in place of uupd's service and timer: plain systemd units
# (files/tuna/updates/) that stage the system image, update Flatpaks and leave
# Homebrew to Universal Blue's own brew units. Disabling tuna-update.timer
# turns all of it off (Tuna Settings, Software Updates).
kind: manual

sources:
- kind: local
  path: files/tuna/updates

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 tuna-update "%{install-root}/usr/libexec/tuna-update"
  - install -Dm0644 -t "%{install-root}%{indep-libdir}/systemd/system" tuna-update.service tuna-update.timer
  - install -Dm0644 -t "%{install-root}%{indep-libdir}/systemd/user" tuna-update-flatpak.service tuna-update-flatpak.timer
  # A static want: the service itself asks whether updates are on.
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/user/timers.target.wants"
    ln -s ../tuna-update-flatpak.timer "%{install-root}%{indep-libdir}/systemd/user/timers.target.wants/"
  - install -Dm0644 brew.conf "%{install-root}%{indep-libdir}/systemd/system/brew-update.service.d/50-tuna-update.conf"
  - install -Dm0644 brew.conf "%{install-root}%{indep-libdir}/systemd/system/brew-upgrade.service.d/50-tuna-update.conf"
  - |
    install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/01-tuna-update.preset"
    echo 'enable tuna-update.timer' > "%{install-root}%{indep-libdir}/systemd/system-preset/01-tuna-update.preset"
