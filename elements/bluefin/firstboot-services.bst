kind: manual

sources:
- kind: local
  path: files/firstboot
- kind: local
  path: files/service-overrides

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm644 ublue-boot-timeout.service "%{install-root}/usr/lib/systemd/system/ublue-boot-timeout.service"
  - install -d "%{install-root}/usr/lib/systemd/system/multi-user.target.wants"
  - ln -sf ../ublue-boot-timeout.service "%{install-root}/usr/lib/systemd/system/multi-user.target.wants/ublue-boot-timeout.service"
  - install -Dm644 "flatpak-preinstall.service.d/condition-check.conf" "%{install-root}/usr/lib/systemd/system/flatpak-preinstall.service.d/condition-check.conf"
  - install -Dm644 "flatpak-preinstall.service.d/archive-locale.conf" "%{install-root}/usr/lib/systemd/system/flatpak-preinstall.service.d/archive-locale.conf"
  - install -Dm644 "flatpak-preinstall.service.d/offline-retry.conf" "%{install-root}/usr/lib/systemd/system/flatpak-preinstall.service.d/offline-retry.conf"
  - install -Dm644 "flatpak-preinstall.service.d/unused-cleanup.conf" "%{install-root}/usr/lib/systemd/system/flatpak-preinstall.service.d/unused-cleanup.conf"
  - install -Dm644 "flatpak-preinstall/ohio_flatpak_preinstall.py" "%{install-root}/usr/lib/ohio/python/ohio_flatpak_preinstall.py"
  - install -Dm755 "flatpak-preinstall/ohio-flatpak-preinstall" "%{install-root}/usr/libexec/ohio-flatpak-preinstall"
  - install -Dm755 "flatpak-preinstall/ohio-flatpak-preinstall-notify" "%{install-root}/usr/libexec/ohio-flatpak-preinstall-notify"
  - install -Dm644 "flatpak-preinstall/ohio-flatpak-preinstall-notify.service" "%{install-root}/usr/lib/systemd/user/ohio-flatpak-preinstall-notify.service"
  - install -d "%{install-root}/usr/lib/systemd/user/graphical-session.target.wants"
  - ln -sf ../ohio-flatpak-preinstall-notify.service "%{install-root}/usr/lib/systemd/user/graphical-session.target.wants/ohio-flatpak-preinstall-notify.service"
  - install -d "%{install-root}/usr/lib/systemd/user-preset"
  - |
    cat > "%{install-root}/usr/lib/systemd/user-preset/80-ohio-flatpak-preinstall-notify.preset" <<'PRESET'
    enable ohio-flatpak-preinstall-notify.service
    PRESET
  - install -Dm755 "NetworkManager/dispatcher.d/80-ohio-flatpak-preinstall" "%{install-root}/usr/lib/NetworkManager/dispatcher.d/80-ohio-flatpak-preinstall"
  - install -Dm644 "flatpak-system-helper.service.d/no-revokefs.conf" "%{install-root}/usr/lib/systemd/system/flatpak-system-helper.service.d/no-revokefs.conf"
  - install -Dm644 "firewalld.service.d/10-ohio-dbus-order.conf" "%{install-root}/usr/lib/systemd/system/firewalld.service.d/10-ohio-dbus-order.conf"
  - install -Dm644 "gvfs-daemon.service.d/10-ssh-agent.conf" "%{install-root}/usr/lib/systemd/user/gvfs-daemon.service.d/10-ssh-agent.conf"
  - "%{install-extra}"
