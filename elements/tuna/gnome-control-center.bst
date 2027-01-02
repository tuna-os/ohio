# Overrides gnome-build-meta's core/gnome-control-center.bst (see the
# junction in elements/gnome-build-meta.bst): the same 51.1 release with
# the patches Ohio carries in patches/gnome-control-center/:
#
# - 0001 adds Tuna Desktop's colour-vision filter rows ("Color Filters" and
#   "Filter") to Accessibility > Seeing, writing org.tuna.shell.color-filter
#   (tuna-desktop docs/color-filters.md, tuna-desktop#1643). GNOME has no
#   such setting (gnome-shell#6569, gnome-control-center#2416); the rows stay
#   hidden where the schema is missing. Carried until GNOME has its own
#   colour filter setting, then replaced by it.
# - 0002 names an Online Accounts provider that Settings has no strings for
#   after the provider itself, rather than "Other": the Matrix provider in
#   Ohio's GNOME Online Accounts showed as an "Other" row (tuna-desktop
#   #1546, docs/accounts/2026-12-09-matrix-journey). It also gives that row
#   the description "Chat". Carried for as long as that provider is.
# - 0003 watches org.freedesktop.UPower.PowerProfiles asynchronously instead
#   of blocking panel init on a synchronous D-Bus proxy and GetAll call, so
#   Settings stays responsive when power-profiles-daemon activation stalls
#   (tuna-os/ohio#153) and recovers when the service appears. Carried until
#   upstream GNOME Settings loads Power Profiles asynchronously.
# - 0004 adds an "Account Identity" row to Applications > app permissions for
#   the org.tunaos.portal.Accounts grant (tuna-os/ohio#313). The grant lives in
#   org.freedesktop.impl.portal.PermissionStore, table "accounts", resource
#   "identity", value ["yes"] or ["no"]; the row is hidden unless the app has
#   an entry, the switch writes yes/no, and "Reset" deletes the entry. Carried
#   until the accounts portal grant format changes or GNOME gains a generic
#   portal-grants UI.
# - 0005 adds a "Remote Support (Tuna Remote)" row to System > Remote Desktop >
#   Desktop Sharing (tuna-os/ohio#341). It launches org.tunaos.Remote.desktop
#   and is shown only while that entry is installed, on the host or as a
#   Flatpak; Ohio does not install Tuna Remote. The build runs the patch's test
#   (see build-commands). Carried until Ohio stops offering Tuna Remote from
#   Settings, or Tuna Desktop has its own Settings app.
# - 0006 adds a Speech page to Accessibility (and a Voice row on Seeing)
#   to pick the Spiel voice, speed and pitch and test it. It writes libspiel's
#   default voice and Orca's speech keys (tuna/spiel/orca-defaults.bst), so
#   Orca and other Spiel clients follow. Carried as long as Orca and Spiel
#   have no settings of their own in GNOME Settings.
# - 0007 also writes the voice to Tuna Desktop's Read Aloud (org.tuna.speech)
#   and shows its shortcut and notification settings on the Speech page where
#   that schema is installed. Carried with 0006.
# - 0008 shows Tuna Desktop's dictation switch (org.tuna.dictation enabled)
#   and its shortcut (org.tuna.shell.keybindings dictate, F9) on the Speech
#   page where that key is installed. Carried with 0006.
# - 0009 shows Tuna Desktop's Super tap action on Keyboard where
#   org.tuna.shell.keyboard has the super-tap-action enum.
#
# Keep the source and dependencies in step with upstream's element; when
# gnome-build-meta moves Settings to a new release, rebase the patches onto
# it. The build tools are freedesktop-sdk's meson stack in place of GNOME's
# recc wrapper.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:gnome-control-center/51/gnome-control-center-51.1.tar.xz
  ref: 1054976c2f1977f770ba134b872f547c89db7005e4422f09a96d521379c083cb
- kind: git_repo
  url: gnome:libgxdp.git
  directory: subprojects/libgxdp
  ref: df896e3412b749947bc6f62a91a1aac8e6b6d19b
- kind: patch_queue
  path: patches/gnome-control-center

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
# These two are more like runtime deps of the tests suite
- gnome-build-meta.bst:core-deps/setxkbmap.bst
- gnome-build-meta.bst:core-deps/xvfb.bst
- gnome-build-meta.bst:sdk/gtk-doc.bst
- gnome-build-meta.bst:sdk/blueprint-compiler.bst

runtime-depends:
- gnome-build-meta.bst:core-deps/power-profiles-daemon.bst

depends:
- gnome-build-meta.bst:core-deps/NetworkManager.bst
- gnome-build-meta.bst:core-deps/boltd.bst
- gnome-build-meta.bst:core-deps/colord-gtk.bst
- gnome-build-meta.bst:core-deps/colord.bst
- gnome-build-meta.bst:core-deps/gnome-online-accounts.bst
- gnome-build-meta.bst:core-deps/gsound.bst
- gnome-build-meta.bst:core-deps/ibus-daemon.bst
- gnome-build-meta.bst:core-deps/libgtop.bst
- gnome-build-meta.bst:core-deps/libnma.bst
- gnome-build-meta.bst:core-deps/malcontent.bst
- gnome-build-meta.bst:core-deps/system-config-printer.bst
- gnome-build-meta.bst:core-deps/udisks2.bst
- gnome-build-meta.bst:core-deps/upower.bst
- gnome-build-meta.bst:core/gnome-bluetooth.bst
- gnome-build-meta.bst:core/gnome-color-manager.bst
- gnome-build-meta.bst:core/gnome-desktop.bst
- gnome-build-meta.bst:core/gnome-settings-daemon.bst
- gnome-build-meta.bst:core/tecla.bst
- gnome-build-meta.bst:sdk/adwaita-icon-theme.bst
- gnome-build-meta.bst:sdk/gdk-pixbuf.bst
- gnome-build-meta.bst:sdk/glib.bst
- gnome-build-meta.bst:sdk/gsettings-desktop-schemas.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libadwaita.bst
- tuna/spiel/libspiel.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/samba.bst
- freedesktop-sdk.bst:components/gstreamer.bst
- freedesktop-sdk.bst:components/libwacom.bst
- freedesktop-sdk.bst:components/modemmanager.bst
- freedesktop-sdk.bst:components/pwquality.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  meson-local: >-
    -Ddocumentation=true
    -Dmalcontent=true

config:
  build-commands:
    (>):
    # Patch 0005's test: a fixture desktop entry, no display or session bus.
    - |
      meson test -C %{build-dir} --no-rebuild --print-errorlogs test-tuna-remote-launcher
