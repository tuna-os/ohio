# Overrides gnome-build-meta's core/orca.bst (see the junction in
# elements/gnome-build-meta.bst): the same Orca release, built with its Spiel
# backend (-Dspiel=true) against tuna/spiel/libspiel.bst. Orca's default
# speech system stays Speech Dispatcher (speech-server-factory
# "speechdispatcherfactory"); users can pick Spiel in Orca's preferences or
# run `orca --speech-system spiel` (docs/speech.md).
#
# The tar source must stay in lockstep with gnome-build-meta's
# core/orca.bst: the core-junctions update copies it
# (scripts/update_sources.py, sync_orca). Keep the rest in step with
# upstream's element at each junction bump; the build tools are
# freedesktop-sdk's meson stack in place of GNOME's recc wrapper.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:orca/51/orca-51.1.tar.xz
  ref: 22829394474e9fde7fdd46b03a98c9a98eb595106b21fb71afdbe2f82436077b

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/systemd.bst

depends:
- gnome-build-meta.bst:core-deps/brltty.bst
- gnome-build-meta.bst:core-deps/dasbus.bst
- gnome-build-meta.bst:core-deps/pyatspi.bst
- gnome-build-meta.bst:sdk/at-spi2-core.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst
- gnome-build-meta.bst:sdk/gtk+-3.bst
- gnome-build-meta.bst:sdk/pygobject.bst
- gnome-build-meta.bst:sdk/yelp-tools.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/speech-dispatcher.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- tuna/spiel/libspiel.bst

variables:
  meson-local: >-
    -Dmathcat=false
    -Dspiel=true
