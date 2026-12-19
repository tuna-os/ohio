# Boot-time reconciliation of inherited vendor Flatpak remote filters (such as
# Bluefin's /usr/share/ublue-os/flatpak-blocklist on system Flathub) after an
# in-place bootc switch to Ohio (tuna-os/ohio#192). Missing vendor filters
# under /usr/share/ are reconciled against /etc/flatpak/remotes.d/ and
# /usr/share/flatpak/remotes.d/, while explicit administrator policies and
# available filter files (such as FlatPark's) are preserved.
kind: manual

sources:
- kind: local
  path: files/tuna/flatpak-remote-migrate

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:components/flatpak.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 ohio-flatpak-remote-migrate "%{install-root}%{prefix}/libexec/ohio-flatpak-remote-migrate"
  - install -Dm0644 ohio-flatpak-remote-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-flatpak-remote-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
  - ln -sf ../ohio-flatpak-remote-migrate.service "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-flatpak-remote-migrate.service"
  - install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-flatpak-remote-migrate.preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-flatpak-remote-migrate.preset" <<'PRESET'
    enable ohio-flatpak-remote-migrate.service
    PRESET
