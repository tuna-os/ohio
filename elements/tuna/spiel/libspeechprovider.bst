# libspeechprovider (project-spiel): the library and D-Bus interface
# (org.freedesktop.Speech.Provider) that Spiel speech providers implement.
# Built from main: the last tag (SPEECHPROVIDER_1_0_3, 2024) predates the
# soname versioning and the installed-interface path in the .pc file that
# libspiel reads. See docs/speech.md.
kind: meson

sources:
- kind: git_repo
  url: github:project-spiel/libspeechprovider.git
  track: main
  ref: SPEECHPROVIDER_1_0_3-18-g54b6013c2529e208e6a3385076e686fa1c71ef93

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
    -Drust-bindings=false
