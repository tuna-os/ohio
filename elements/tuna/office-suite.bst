# The TunaOS office suite (Letters, Tables, Decks) from tuna-os/gtk-office-suite,
# preinstalled as Flatpaks (tuna-desktop docs/design/accounts-collab-office.md,
# phase 0):
#
# - remotes.d adds the tuna-os Flatpak remote system-wide, so the apps update
#   with the rest of the Flatpaks. It is the remote the live ISO already
#   installs the installer from (ohio/src/install-flatpaks.sh).
# - preinstall.d names the three apps for flatpak-preinstall.service
#   (bluefin/firstboot-services.bst), which installs them on first boot and
#   never reinstalls one the person removed.
kind: manual

sources:
- kind: local
  path: files/tuna/office-suite

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 tuna-os.flatpakrepo "%{install-root}%{datadir}/flatpak/remotes.d/tuna-os.flatpakrepo"
  - install -Dm0644 org.tunaos.office.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.office.preinstall"
