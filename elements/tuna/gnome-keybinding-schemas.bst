# GNOME Shell's and Mutter's settings schemas, and GNOME Settings' keyboard
# shortcut lists for them, without GNOME Shell or Mutter themselves.
#
# Tuna Desktop reads org.gnome.shell.keybindings, org.gnome.mutter.keybindings
# and org.gnome.mutter (edge-tiling, dynamic workspaces, center-new-windows,
# auto-maximize) live when they are installed, and GNOME 51's defaults when
# they are not. Without them a user's own bindings and Bluefin's overrides of
# those keys were ignored, and Settings > Keyboard > View and Customize
# Shortcuts listed no Navigation, Windows, Screenshots or Shell system keys:
# gnome-control-center skips a list whose schema is missing
# (tuna-desktop docs/keybinding-parity.md).
#
# 00_org.gnome.shell.gschema.override carries GNOME's session defaults for
# org.gnome.mutter ([org.gnome.mutter:GNOME]: edge-tiling, dynamic
# workspaces, attach-modal-dialogs, workspaces-only-on-primary and
# focus-change-on-pointer-rest on). Tuna's session sets
# XDG_CURRENT_DESKTOP=Tuna:GNOME, so they apply, as they do in GNOME.
#
# 50-mutter-wayland.xml (restore-shortcuts) is left out: Tuna Desktop keeps
# Super+Escape fixed, so Settings must not offer to rebind it.
kind: manual

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- gnome-build-meta.bst:core/gnome-shell.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    for schema in org.gnome.shell.gschema.xml org.gnome.mutter.gschema.xml \
        org.gnome.mutter.wayland.gschema.xml 00_org.gnome.shell.gschema.override; do
      install -Dm0644 "%{datadir}/glib-2.0/schemas/${schema}" \
        "%{install-root}%{datadir}/glib-2.0/schemas/${schema}"
    done
  - |
    for list in 50-gnome-shell-launchers.xml 50-gnome-shell-screenshots.xml \
        50-gnome-shell-system.xml 50-mutter-navigation.xml 50-mutter-system.xml \
        50-mutter-windows.xml; do
      install -Dm0644 "%{datadir}/gnome-control-center/keybindings/${list}" \
        "%{install-root}%{datadir}/gnome-control-center/keybindings/${list}"
    done
  - |
    # Fail the build if a schema lost its keys upstream.
    for key in toggle-tiled-left switch-monitor; do
      grep -q "name=\"${key}\"" "%{install-root}%{datadir}/glib-2.0/schemas/org.gnome.mutter.gschema.xml"
    done
    grep -q 'id="org.gnome.shell.keybindings"' "%{install-root}%{datadir}/glib-2.0/schemas/org.gnome.shell.gschema.xml"
    grep -q '^\[org.gnome.mutter:GNOME\]' "%{install-root}%{datadir}/glib-2.0/schemas/00_org.gnome.shell.gschema.override"
