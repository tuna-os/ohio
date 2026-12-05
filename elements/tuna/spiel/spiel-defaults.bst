# Spiel's own default: English utterances that name no voice use the
# shipped Piper voice (libspiel's language-voice-mapping, matched by BCP 47
# prefix, so "en-US" and "en-GB" both resolve here). Other languages keep
# libspiel's fallback. Spiel clients and Speech Dispatcher's sd_spiel
# module follow it; Orca does not (it picks voices from its synthesizer, the
# eSpeak NG provider: orca-defaults.bst).
kind: manual

build-depends:
- core/sandbox-tools.bst

depends:
- tuna/spiel/libspiel.bst
- tuna/spiel/speech-provider-piper.bst
- tuna/spiel/piper-voice-en-us-ljspeech-high.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    install -d "%{install-root}%{datadir}/glib-2.0/schemas"
    cat > "%{install-root}%{datadir}/glib-2.0/schemas/50-ohio-spiel.gschema.override" <<'EOT'
    [org.monotonous.libspiel]
    language-voice-mapping={'en': ('ai.piper.Speech.Provider', 'en_US-ljspeech-high')}
    EOT
