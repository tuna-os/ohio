# speechd-spiel (tuna-os): sd_spiel, a Speech Dispatcher output module that
# speaks through Spiel, so every Speech Dispatcher client (spd-say, read-aloud
# apps, Orca if switched back to Speech Dispatcher) gets the same voices as
# Spiel clients: Piper's and eSpeak NG's, as "<provider>: <voice>".
#
# Ohio makes it Speech Dispatcher's default module (public integration
# below). The espeak-ng module stays installed and selectable (`spd-say -o
# espeak-ng`, or a client's own module setting).
kind: meson

sources:
- kind: git_repo
  url: github:tuna-os/speechd-spiel.git
  track: main
  ref: 80e559bb4f3914871f238fc296f57c5d01018552

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
# grep and sed for the install commands; the meson stack has neither.
- freedesktop-sdk.bst:bootstrap/grep.bst
- freedesktop-sdk.bst:bootstrap/sed.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/gstreamer.bst
# gstreamer-app, and audioconvert and friends for libspiel
- freedesktop-sdk.bst:components/gstreamer-plugins-base.bst
# autoaudiosink, for libspiel's real playback
- freedesktop-sdk.bst:components/gstreamer-plugins-good.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/speech-dispatcher.bst
- tuna/spiel/libspiel.bst

variables:
  meson-local: >-
    -Dtests=false

config:
  install-commands:
    (>):
    # Upstream caps the rate at 2.5 for a crash of the eSpeak provider above
    # ~450 words per minute; the forked provider (speech-provider-espeak.bst)
    # is fixed, so allow the espeak-ng module's own maximum, 449/170.
    - |
      conf="%{install-root}%{sysconfdir}/speech-dispatcher/modules/spiel.conf"
      grep -q '^SpielMaxRate 2.5$' "$conf"
      sed -i 's/^SpielMaxRate 2.5$/SpielMaxRate 2.64/' "$conf"
    - install -Dm0644 COPYING "%{install-root}%{datadir}/licenses/speechd-spiel/COPYING"

public:
  bst:
    integration-commands:
    # Spiel is Speech Dispatcher's default module. speechd 0.12 reads only
    # speechd.conf (no drop-in directory), so set its DefaultModule line.
    - |
      conf=%{sysconfdir}/speech-dispatcher/speechd.conf
      if grep -q '^ *DefaultModule ' "$conf"; then
        sed -i 's/^ *DefaultModule .*/DefaultModule spiel/' "$conf"
      else
        printf '\n# Ohio: speak through Spiel (speechd-spiel); espeak-ng stays available.\nDefaultModule spiel\n' >> "$conf"
      fi
      grep -q '^DefaultModule spiel$' "$conf"
