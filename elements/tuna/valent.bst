# Valent (tuna-os/valent), phone integration (KDE Connect protocol),
# preinstalled as a Flatpak from FlatPark the way tuna/blueshell.bst
# preinstalls Blueshell. preinstall.d names the app for
# flatpak-preinstall.service (bluefin/firstboot-services.bst), which installs
# it on first boot from FlatPark, whose signed remote bluefin/common.bst
# already installs, and never reinstalls it once the person removed it. Its
# Files "Send to Device" host extension is tuna/valent-nautilus.bst.
kind: manual

sources:
- kind: local
  path: files/tuna/valent

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 org.tunaos.valent.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.valent.preinstall"
