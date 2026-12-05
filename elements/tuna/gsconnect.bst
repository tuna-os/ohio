# GSConnect's daemon (org.gnome.Shell.Extensions.GSConnect, a GJS
# GApplication) for Tuna's GSConnect extension (tuna-desktop
# docs/extension-ports.md). Same source and build as
# bluefin/shell-extensions/gsconnect.bst, without core/gnome-shell.bst: Ohio
# has no GNOME Shell, and the daemon runs without it. Its only use of a
# GNOME Shell library, the Gvc typelib for the system-volume plugin, is an
# optional import.
kind: meson

sources:
- kind: git_repo
  url: github:gsconnect/gnome-shell-extension-gsconnect.git
  track: v*
  ref: v74-0-g61cc76b966f95a19d396fe0fc42a755fcb902bd4

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/desktop-file-utils.bst

depends:
- freedesktop-sdk.bst:components/gettext.bst
- gnome-build-meta.bst:sdk/glib.bst
- gnome-build-meta.bst:sdk/gjs.bst

variables:
  strip-binaries: ""
