# Overrides gnome-build-meta's core/orca.bst (see the junction in
# elements/gnome-build-meta.bst): Orca from the gnome-51 branch, the series
# gnome-build-meta tracks, with tuna-os/orca-spiel's Spiel-parity patches
# (patches/orca/, from that repository's patches/gnome-51/) and built with
# its Spiel backend (-Dspiel=true) against tuna/spiel/libspiel.bst. The
# patches need the git tree: they touch files the release tarballs leave
# out. patches/orca/0013 is Ohio's own: Orca reads only user values from
# GSettings, so it also honours defaults set in a dconf system database or a
# schema override. Ohio makes Spiel Orca's default speech system that way
# (tuna/spiel/orca-defaults.bst); Speech Dispatcher stays available in
# Orca's Preferences and with `orca --speech-system speechdispatcherfactory`
# (docs/speech.md).
#
# track-bst-sources follows the branch and checks that the patches still
# apply. When gnome-build-meta moves to a new GNOME series, move `track`
# and take the matching patches/<series>/ from tuna-os/orca-spiel. Keep the
# dependencies in step with upstream's element; the build tools are
# freedesktop-sdk's meson stack in place of GNOME's recc wrapper.
kind: meson

sources:
- kind: git_repo
  url: gnome:orca.git
  track: gnome-51
  ref: 51.2-11-gef8e6aa64455c60da385cd77d99bf561645f0806
- kind: patch_queue
  path: patches/orca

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
