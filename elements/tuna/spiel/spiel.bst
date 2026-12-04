# Ohio's speech synthesis on Spiel (project-spiel), added to the image by
# bluefin/deps.bst. Speech Dispatcher stays stock with espeak-ng (from
# gnome-build-meta through Orca), and Orca, built with its Spiel backend
# (tuna/orca.bst), still defaults to Speech Dispatcher. docs/speech.md has
# the user-facing side.
kind: stack

depends:
- tuna/spiel/libspeechprovider.bst
- tuna/spiel/libspiel.bst
- tuna/spiel/speech-provider-espeak.bst
# The swap point for the libpiper (piper1-gpl) port of the provider.
- tuna/spiel/speech-provider-piper.bst
- tuna/spiel/piper-voice-en-us-ljspeech-high.bst
- tuna/spiel/spiel-defaults.bst
# Reserved: the Speech Dispatcher output module that forwards speechd
# clients to Spiel (being written separately) goes here as
# tuna/spiel/speechd-spiel-bridge.bst, with its speechd.conf drop-in.
