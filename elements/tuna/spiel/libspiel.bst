# libspiel (project-spiel): the client library that discovers Speech
# Provider services on the session bus and plays their audio through
# GStreamer. Orca's Spiel backend uses it through GObject introspection
# (Spiel-1.0), and the `spiel` command line tool comes with it.
kind: meson

# Built from tuna-os/libspiel, Tuna's fork (branch `tuna`, see its
# UPSTREAM.md): libspiel 1.0.5 with the SSML mark name read from the key the
# provider source posts it under (Orca's Say All tracks its position by
# marks), the audio sink kept prepared between utterances (key echo
# latency), events timed to playback, no autoaudiosink needed to create a
# speaker, and the interface file copied from the libspeechprovider found,
# so it builds against the installed library on any meson. Pinned together
# with libspeechprovider.bst and speech-provider-espeak.bst (the forked
# provider advertises marks, whose names only this libspiel delivers); each
# pin is the `ref:` line below.
#
# Needs >= 1.0.2, the first release that passes the utterance language to
# the provider (before it, eSpeak NG read French with English rules).
# To go back to upstream: github:project-spiel/libspiel.git, track SPIEL_*.
sources:
- kind: git_repo
  url: github:tuna-os/libspiel.git
  track: SPIEL_*+tuna*
  ref: SPIEL_1_0_5+tuna2-0-g68d12de5ad7583fb45e3a88949df41a9cf7fa83d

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
    -Dintrospection=true
