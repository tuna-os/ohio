# libspiel (project-spiel): the client library that discovers Speech
# Provider services on the session bus and plays their audio through
# GStreamer. Orca's Spiel backend uses it through GObject introspection
# (Spiel-1.0), and the `spiel` command line tool comes with it.
#
# SPIEL_1_0_4 takes libspeechprovider from pkg-config. main after it copies
# the interface XML from a subproject path when meson < 1.14, which breaks a
# build against the system library.
kind: meson

sources:
- kind: git_repo
  url: github:project-spiel/libspiel.git
  track: SPIEL_*
  ref: SPIEL_1_0_4-0-g2ab0230a7e685c57b5cca0498e9ddbad56c2f61e

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/python3.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/gstreamer.bst
- freedesktop-sdk.bst:components/gstreamer-plugins-base.bst
- tuna/spiel/libspeechprovider.bst

variables:
  meson-local: >-
    -Dtests=false
    -Ddocs=false
    -Dutils=true
