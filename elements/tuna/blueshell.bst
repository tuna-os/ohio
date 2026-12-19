# Blueshell (tuna-os/blueshell), the container-native terminal, is a
# preinstalled Flatpak from FlatPark rather than a binary built into the
# image: Ohio has one terminal and every launch path names it.
#
# preinstall.d names the app for flatpak-preinstall.service
# (bluefin/firstboot-services.bst), which installs it on first boot from
# FlatPark, whose signed remote bluefin/common.bst already installs, and
# never reinstalls it once the person removed it. The desktop file the
# Flatpak exports is what org.tunaos.blueshell.desktop resolves to, for the
# dock, xdg-terminal-exec (tuna/branding.bst) and the keybindings
# (files/dconf/06-dakota-keybindings).
kind: manual

sources:
- kind: local
  path: files/tuna/blueshell

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/sed.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 org.tunaos.blueshell.preinstall "%{install-root}%{datadir}/flatpak/preinstall.d/org.tunaos.blueshell.preinstall"
  # Files' "Open in" entry names and opens the Blueshell Flatpak; the host
  # has no ghostty binary to launch any more. Ghostty's extension comes from
  # files/tuna/blueshell, since Ghostty's source is no longer built here.
  - install -Dm0644 ghostty_nautilus.py "%{install-root}%{datadir}/nautilus-python/extensions/ghostty.py"
  - |
    sed -i -e "s|_('Open in Ghostty')|'Open in Blueshell'|" \
      -e "s|icon='com.mitchellh.ghostty'|icon='org.tunaos.blueshell'|" \
      -e "s|cmd = \['ghostty', |cmd = ['/usr/bin/flatpak', 'run', 'org.tunaos.blueshell', |" \
      "%{install-root}%{datadir}/nautilus-python/extensions/ghostty.py"
  # KDE's service menu has no file manager to read it on Ohio.
  - rm -rf "%{install-root}%{datadir}/kio"
