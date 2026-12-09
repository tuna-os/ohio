# Compass (tuna-os/compass), the keyboard-first launcher, preinstalled as a
# Flatpak (tuna-desktop docs/design/compass-integration.md, "Packaging").
# preinstall.d names the app for flatpak-preinstall.service
# (bluefin/firstboot-services.bst), which installs it on first boot from
# FlatPark, whose signed remote bluefin/common.bst already installs, and never
# reinstalls it once the person removed it. The launch key, launcher and
# window grants and the search provider are dconf defaults in
# files/dconf/13-tuna-compass (tuna/extension-defaults.bst).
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
