# The office suite's headless converter, as a host binary for the Files
# thumbnailer (tuna/office-suite.bst). GnomeDesktop runs thumbnailers in a
# sandbox where `flatpak run` cannot work, so the copy inside the Letters
# Flatpak cannot be used (tuna-os/ohio#601). The upstream release binary, from
# the letters tarball and pinned to the checksum the release publishes; only
# the converter and its licence are installed. It links glibc alone.
kind: manual

sources:
- kind: tar
  base-dir: ''
  (?):
  - arch == "x86_64":
      url: github_files:tuna-os/gtk-office-suite/releases/download/v2.1.149/letters-x86_64.tar.gz
      ref: 79835b29eeb431686df250c5c3316473d60383dca1194687ebb15fae9d7d99b9
  - arch == "aarch64":
      url: github_files:tuna-os/gtk-office-suite/releases/download/v2.1.149/letters-aarch64.tar.gz
      ref: 5fa70f56edcfb3bf72ea2cffcd830591bda348e6f017f5bb4f7ee2bc1cfae06d

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm755 bin/suite-convert "%{install-root}%{bindir}/suite-convert"
  - install -Dm644 share/licenses/org.tunaos.letters/letters-rust/LICENSE "%{install-root}%{datadir}/licenses/suite-convert/LICENSE"
