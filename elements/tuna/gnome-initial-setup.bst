# Overrides gnome-build-meta's core/gnome-initial-setup.bst (see the
# junction in elements/gnome-build-meta.bst): the same 51.1 release with
# the patches Ohio carries in patches/gnome-initial-setup/:
#
# - 0001 adds the AI Assistant page (#240, tuna-desktop#1916). It runs in
#   first-login (existing-user) mode, so a provider sign-in lands in the
#   person's own home, and only where Oh My Pi (`omp`) is on PATH. It is
#   offered once, None is chosen and Skip leaves org.tuna.shell
#   default-agent empty, so every agent feature stays off; it writes the
#   key only where Tuna Desktop's schema has it. Upstream turns
#   existing-user mode off for GNOME Shell's tour; the patch keeps that for
#   every other page. Carried for as long as Ohio offers a default agent.
#
# - 0002 adds the Online Accounts page before it, in the same mode: a button
#   opens `gnome-control-center online-accounts`. GNOME dropped its own
#   page upstream. Skipping adds no account.
#
# - 0003 marks the Time Zone page complete even when no location has been
#   selected (offline or GeoClue lookup failure), so Next stays enabled and
#   continuing leaves the system time zone unchanged (#460). Carried here
#   and not sent upstream (#469); drop it if GNOME fixes this itself and
#   gnome-build-meta ships that release.
#
# - 0004 shows a banner while GNetworkMonitor reports no network, naming
#   what will not work until then; every page can still be completed
#   (#511). Pending upstream; drop it once a GNOME release says the same
#   and gnome-build-meta ships it.
#
# - 0005 ends first login without the summary page where the account already
#   has gnome-initial-setup-done, which new-account setup's copy worker gives
#   it, so "All done" shows once (#533). Carried as long as 0001 and 0002.
#
# Keep the source and dependencies in step with upstream's element; when
# gnome-build-meta moves Initial Setup to a new release, rebase the patches
# onto it. The build tools are freedesktop-sdk's meson stack in place of
# GNOME's recc wrapper.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:gnome-initial-setup/51/gnome-initial-setup-51.1.tar.xz
  ref: 5883085d341b2ecff6e01cc7cb1ad42f2f3d2cff4c43144b47542c806fd6e682
- kind: patch_queue
  path: patches/gnome-initial-setup

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst

depends:
- gnome-build-meta.bst:core-deps/NetworkManager.bst
- gnome-build-meta.bst:core-deps/geocode-glib.bst
- gnome-build-meta.bst:core-deps/gnome-online-accounts.bst
- gnome-build-meta.bst:core-deps/ibus-daemon.bst
- gnome-build-meta.bst:core-deps/libgweather.bst
- gnome-build-meta.bst:core-deps/libnma.bst
- gnome-build-meta.bst:core-deps/librest.bst
- gnome-build-meta.bst:core-deps/malcontent.bst
- gnome-build-meta.bst:core-deps/upower.bst
- gnome-build-meta.bst:core/gdm.bst
- gnome-build-meta.bst:core/gnome-desktop.bst
- gnome-build-meta.bst:sdk/adwaita-icon-theme.bst
- gnome-build-meta.bst:sdk/glib.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libadwaita.bst
- gnome-build-meta.bst:sdk/webkitgtk-6.0.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst
- freedesktop-sdk.bst:components/geoclue-libs.bst
- freedesktop-sdk.bst:components/gstreamer.bst
- freedesktop-sdk.bst:components/pwquality.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  meson-local: >-
    -Dparental_controls=enabled
