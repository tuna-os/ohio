# Orca speaks through Spiel by default, with the eSpeak NG provider: instant
# key echo at high rates (17.5 ms median against Speech Dispatcher's 25 ms
# with the forked libspiel), and Say All that follows SSML marks. Piper is a
# synthesizer choice away in Settings > Accessibility > Speech (or Orca's
# Preferences). Orca speaks everything, key echo and Say All, with one
# synthesizer, so Piper for reading and eSpeak NG for key echo is not
# possible; the Speech page sets it for both.
#
# These go in the distro dconf system database, for Orca's default profile.
# Stock Orca reads only user values and would ignore them; Ohio's
# patches/orca/0013 makes it honour administrator defaults (tuna/orca.bst).
# A user's own choice in Orca's Preferences is stored in their dconf and
# wins, including switching the speech system back to Speech Dispatcher.
kind: manual

build-depends:
- core/sandbox-tools.bst

depends:
- tuna/orca.bst
- tuna/spiel/speech-provider-espeak.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    install -d "%{install-root}%{sysconfdir}/dconf/db/distro.d"
    cat > "%{install-root}%{sysconfdir}/dconf/db/distro.d/50-ohio-orca-spiel" <<'EOT'
    # Ohio: Orca on Spiel with the eSpeak NG provider (elements/tuna/spiel/orca-defaults.bst)
    [org/gnome/orca/default/speech]
    speech-server-factory='spiel'
    synthesizer='org.espeak.Speech.Provider'
    EOT
