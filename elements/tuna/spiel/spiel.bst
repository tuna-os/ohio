# Ohio's speech synthesis on Spiel, added to the image by bluefin/deps.bst
# (docs/speech.md):
# - Spiel itself and its two providers, eSpeak NG and Piper (on libpiper),
#   with the default English Piper voice; Spiel speaks English with Piper.
# - Orca, built with its Spiel backend (tuna/orca.bst), defaults to Spiel
#   with the eSpeak NG provider.
# - Speech Dispatcher's default module is sd_spiel (speechd-spiel), so its
#   clients get the same voices; its espeak-ng module stays available.
#
# The tuna-os forks are pinned together, one `ref:` line each:
# libspeechprovider.bst, libspiel.bst and speech-provider-espeak.bst.
kind: stack

depends:
- tuna/spiel/libspeechprovider.bst
- tuna/spiel/libspiel.bst
- tuna/spiel/speech-provider-espeak.bst
- tuna/spiel/libpiper.bst
- tuna/spiel/speech-provider-piper.bst
- tuna/spiel/speech-provider-kokoro.bst
- tuna/spiel/kokoro-model-int8.bst
- tuna/spiel/piper-voice-en-us-ljspeech-high.bst
- tuna/spiel/spiel-defaults.bst
- tuna/spiel/speechd-spiel.bst
- tuna/spiel/orca-defaults.bst
