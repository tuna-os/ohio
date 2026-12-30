# Kokoro-82M for speech-provider-kokoro: the int8 ONNX model (92 MB) and the
# voices file (28 MB, 54 voices) from kokoro-onnx's model-files-v1.0 release,
# in the directory the provider searches (<datadir>/kokoro). The weights are
# Apache-2.0 (hexgrad/Kokoro-82M); the model card, the only record of that
# licence, is installed with them. The int8 file is the smaller of the two
# published sizes (fp32 is 326 MB).
kind: manual

sources:
- kind: remote
  url: github_files:thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
  ref: 6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb
  filename: kokoro-v1.0.int8.onnx
- kind: remote
  url: github_files:thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
  ref: bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
  filename: voices-v1.0.bin
- kind: remote
  url: huggingface:hexgrad/Kokoro-82M/resolve/f3ff3571791e39611d31c381e3a41a3af07b4987/README.md
  ref: 91dcabced89db6f109b8786642f50402d3ee87450e8189589b6f85520e7f4d78
  filename: MODEL_CARD.md

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - install -Dm0644 -t "%{install-root}%{datadir}/kokoro" kokoro-v1.0.int8.onnx voices-v1.0.bin
  - install -Dm0644 MODEL_CARD.md "%{install-root}%{datadir}/licenses/kokoro-model/MODEL_CARD.md"
