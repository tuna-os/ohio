# Compass (tuna-os/compass), the keyboard-first launcher, preinstalled as a
# Flatpak (tuna-desktop docs/design/compass-integration.md, "Packaging").
# preinstall.d names the app for flatpak-preinstall.service
# (bluefin/firstboot-services.bst), which installs it on first boot from
# FlatPark, whose signed remote bluefin/common.bst already installs, and never
# reinstalls it once the person removed it. The launch key, launcher and
# window grants and the search provider are dconf defaults in
# files/dconf/13-tuna-compass (tuna/extension-defaults.bst). Compass's own
# settings default (no top-bar icon) is files/tuna/compass/compass.json, which
# a flatpak override puts in the sandbox's XDG_CONFIG_DIRS.
kind: manual

sources:
- kind: local
  path: files/tuna/compass

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 org.tunaos.compass.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.compass.preinstall"
  - install -Dm0644 compass.json "%{install-root}%{datadir}/tuna/xdg/compass/compass.json"
  - install -Dm0644 flatpak-override "%{install-root}%{datadir}/factory/var/lib/flatpak/overrides/org.tunaos.compass"
  - |
    install -d "%{install-root}%{indep-libdir}/tmpfiles.d"
    echo 'L /var/lib/flatpak/overrides/org.tunaos.compass - - - - /usr/share/factory/var/lib/flatpak/overrides/org.tunaos.compass' \
      > "%{install-root}%{indep-libdir}/tmpfiles.d/compass-flatpak.conf"
