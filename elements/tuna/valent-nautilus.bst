# Files "Send to Device" through Valent (tuna-os/valent `feat(nautilus)`,
# tuna-desktop docs/valent-parity.md): a nautilus-python extension that
# sends selected files to a paired, connected phone through Valent's public
# D-Bus API. Valent itself is a Flatpak; this host half replaces GSConnect's
# nautilus-gsconnect.py. GPL-3.0-or-later.
kind: manual

sources:
- kind: git_repo
  url: github:tuna-os/valent.git
  track: tuna/main
  ref: tuna-v1.0.0.alpha.49.2-0-g2d35ec98722f6a54c5636c6aadf6a4b1fd453f96

build-depends:
- core/sandbox-tools.bst

depends:
- bluefin/nautilus-python.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm644 data/nautilus/valent-nautilus.py "%{install-root}%{datadir}/nautilus-python/extensions/valent-nautilus.py"
  - install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/valent-nautilus/LICENSE"
