# Tuna extension defaults for Ohio (tuna-desktop docs/extension-ports.md).
#
# - Which Tuna extensions run by default: Dakota's default GNOME Shell
#   extension set, mapped to the Tuna ports.
# - Dakota's dconf keyfiles. bluefin/shell-extensions/custom-command-menu.bst
#   installed them; that element left the image with GNOME Shell, which
#   lost the Ctrl+Alt+T terminal binding and the extension defaults the
#   ports read in place (BudsLink, Sync Folder Toggle).
# - Tuna's built-in Dash to Dock and Blur my Shell, on as Dakota's
#   extensions are (files/dconf/09-tuna-dock, files/dconf/10-tuna-blur).
# - Tuna's clipboard history, on and bound to Super+V
#   (files/dconf/11-tuna-clipboard).
# - Tuna's shake to find the pointer, on in Ohio though off in Tuna
#   (files/dconf/12-tuna-shake-to-find).
# - Compass's launch key, launcher and window grants and search provider
#   (files/dconf/13-tuna-compass; the app is tuna/compass.bst).
# - Bazaar as the store behind the app menu's App Details and Uninstall…
#   (files/dconf/14-tuna-bazaar; Ohio's Bazaar files are tuna/bazaar.bst).
# - Tuna's opt-in agent features, all off: an empty default agent and the
#   open-agent key, which does nothing until one is picked
#   (files/dconf/15-tuna-agents).
# - Tuna's quarter (corner) tiling, on in Ohio though off in Tuna
#   (files/dconf/16-tuna-tiling).
# - Tuna's editable Quick Settings, on in Ohio though off in Tuna
#   (files/dconf/17-tuna-quick-settings).
kind: manual

sources:
- kind: local
  path: files/dconf
  directory: dconf
- kind: local
  path: files/tuna-extensions
  directory: tuna-extensions

build-depends:
- core/sandbox-tools.bst

depends:
- tuna/tuna-desktop.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm644 dconf/06-dakota-keybindings "%{install-root}%{sysconfdir}/dconf/db/distro.d/06-dakota-keybindings"
  - install -Dm644 dconf/08-dakota-extension-defaults "%{install-root}%{sysconfdir}/dconf/db/distro.d/08-dakota-extension-defaults"
  - install -Dm644 dconf/09-tuna-dock "%{install-root}%{sysconfdir}/dconf/db/distro.d/09-tuna-dock"
  - install -Dm644 dconf/10-tuna-blur "%{install-root}%{sysconfdir}/dconf/db/distro.d/10-tuna-blur"
  - install -Dm644 dconf/11-tuna-clipboard "%{install-root}%{sysconfdir}/dconf/db/distro.d/11-tuna-clipboard"
  - install -Dm644 dconf/12-tuna-shake-to-find "%{install-root}%{sysconfdir}/dconf/db/distro.d/12-tuna-shake-to-find"
  - install -Dm644 dconf/13-tuna-compass "%{install-root}%{sysconfdir}/dconf/db/distro.d/13-tuna-compass"
  - install -Dm644 dconf/14-tuna-bazaar "%{install-root}%{sysconfdir}/dconf/db/distro.d/14-tuna-bazaar"
  - install -Dm644 dconf/15-tuna-agents "%{install-root}%{sysconfdir}/dconf/db/distro.d/15-tuna-agents"
  - install -Dm644 dconf/16-tuna-tiling "%{install-root}%{sysconfdir}/dconf/db/distro.d/16-tuna-tiling"
  - install -Dm644 dconf/17-tuna-quick-settings "%{install-root}%{sysconfdir}/dconf/db/distro.d/17-tuna-quick-settings"
  - install -Dm644 tuna-extensions/zz3-tuna-extensions.gschema.override "%{install-root}%{datadir}/glib-2.0/schemas/zz3-tuna-extensions.gschema.override"
