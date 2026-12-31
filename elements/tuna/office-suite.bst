# The TunaOS office suite (Letters, Tables, Decks) from tuna-os/gtk-office-suite,
# preinstalled as Flatpaks (tuna-desktop docs/design/accounts-collab-office.md,
# phase 0), and GNOME Text Editor as the plain-text default:
#
# - preinstall.d names the apps for flatpak-preinstall.service
#   (bluefin/firstboot-services.bst), which installs them on first boot and
#   never reinstalls one the person removed. The suite comes from FlatPark,
#   whose signed remote bluefin/common.bst already installs; Text Editor
#   comes from Flathub.
# - tuna-mimeapps.list (read before mimeapps.list in a Tuna:GNOME session)
#   makes Text Editor the text/plain default, since Letters claims it too.
# - org.tunaos.suite.thumbnailer is the host-side thumbnailer entry:
#   Flatpak does not export thumbnailers/, so Files would otherwise show
#   no previews for suite documents. Its Exec runs the host suite-convert
#   (tuna/suite-convert.bst).
kind: manual

sources:
- kind: local
  path: files/tuna/office-suite

depends:
- tuna/suite-convert.bst

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 org.tunaos.office.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.office.preinstall"
  - install -Dm0644 org.gnome.TextEditor.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.gnome.TextEditor.preinstall"
  - install -Dm0644 tuna-mimeapps.list "%{install-root}%{datadir}/applications/tuna-mimeapps.list"
  - install -Dm0644 org.tunaos.suite.thumbnailer "%{install-root}%{datadir}/thumbnailers/org.tunaos.suite.thumbnailer"
