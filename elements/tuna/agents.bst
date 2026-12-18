# Agents (tuna-os/agents), the omp desktop frontend, preinstalled as a Flatpak
# the way tuna/compass.bst preinstalls Compass. preinstall.d names the app for
# flatpak-preinstall.service (bluefin/firstboot-services.bst), which installs
# it on first boot from FlatPark, whose signed remote bluefin/common.bst
# already installs, and never reinstalls it once the person removed it. Its
# backend, omp, is tuna/omp.bst. Nothing selects it: the agent features stay
# off (files/dconf/15-tuna-agents) until the person picks an agent.
kind: manual

sources:
- kind: local
  path: files/tuna/agents

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 org.tunaos.Agents.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.Agents.preinstall"
