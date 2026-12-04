# Ohio's default English Piper voice: en_US-ljspeech-high, in the layout
# speech-provider-piper reads (<voices-dir>/<voice>/<voice>.onnx{,.json}).
#
# Why this voice: piper1-gpl's docs/COMMERCIAL_USE.md lists it among the
# voices "trained from scratch", so no lessac (research-only) or other
# restricted dataset is anywhere in its chain, and its own dataset, LJ
# Speech, is public domain. It is the highest quality tier Piper publishes
# (22.05 kHz, single US English female speaker). The MODEL_CARD, the only
# record of a voice's licence, is installed with it.
#
# Pinned to a piper-voices revision on Hugging Face, so a retrain upstream
# cannot change what ships without a reviewed bump here.
kind: manual

sources:
- kind: remote
  url: huggingface:rhasspy/piper-voices/resolve/9642c3d66c983be64ac78d7c95eaa30aee17f638/en/en_US/ljspeech/high/en_US-ljspeech-high.onnx
  ref: 5d4f08ba6a2a48c44592eed3ce56bf85e9de3dd4e20df90541ae68a8310c029a
  filename: en_US-ljspeech-high.onnx
- kind: remote
  url: huggingface:rhasspy/piper-voices/resolve/9642c3d66c983be64ac78d7c95eaa30aee17f638/en/en_US/ljspeech/high/en_US-ljspeech-high.onnx.json
  ref: 7e1f4634af596d83cca997fb7a931ba80b70f8a316a2655ee69c55365e0ace14
  filename: en_US-ljspeech-high.onnx.json
- kind: remote
  url: huggingface:rhasspy/piper-voices/resolve/9642c3d66c983be64ac78d7c95eaa30aee17f638/en/en_US/ljspeech/high/MODEL_CARD
  ref: 289f7421072d689a3d91f6c632f486af46f9b8b04417536104a4ea667b8a394b
  filename: MODEL_CARD

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ''
  voice: en_US-ljspeech-high
  voice-dir: '%{datadir}/piper/voices/%{voice}'

config:
  install-commands:
  - install -Dm0644 -t "%{install-root}%{voice-dir}" %{voice}.onnx %{voice}.onnx.json MODEL_CARD
