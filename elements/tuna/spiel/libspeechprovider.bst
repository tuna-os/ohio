# libspeechprovider: the library and D-Bus interface
# (org.freedesktop.Speech.Provider) that Spiel speech providers implement.
# From tuna-os/libspeechprovider, Tuna's fork of project-spiel's (see its
# UPSTREAM.md): the 1.0.3 release with the provider stream's partial-read
# fix, and a libspeech-provider-1.0.so compatibility link, the name the
# providers' Rust bindings link against. Pinned together with libspiel.bst
# and speech-provider-espeak.bst; each pin is the `ref:` line below, and
# track-bst-sources follows the fork's +tunaN tags.
kind: meson

sources:
- kind: git_repo
  url: github:tuna-os/libspeechprovider.git
  track: SPEECHPROVIDER_*+tuna*
  ref: SPEECHPROVIDER_1_0_3+tuna2-0-gd8c52f3b27816c85c49bc21d7037b5f336303701

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/python3.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/glib.bst

variables:
  meson-local: >-
    -Dtests=false
    -Ddocs=false
    -Dintrospection=true
