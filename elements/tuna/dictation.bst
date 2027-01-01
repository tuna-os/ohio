# Dictation, on by default. Tuna Desktop's input method types the text
# (tuna/tuna-desktop.bst) and Hex recognises it, preinstalled as a Flatpak the
# way tuna/agents.bst preinstalls Agents. The dconf default turns the dictation
# key on.
kind: manual

sources:
- kind: local
  path: files/tuna/dictation

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 io.github.anomalyco.Hex.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/io.github.anomalyco.Hex.preinstall"
  - install -Dm0644 16-tuna-dictation "%{install-root}%{sysconfdir}/dconf/db/distro.d/16-tuna-dictation"
