# The Zig that Blueshell's minimum_zig_version names. Zig breaks
# compatibility between minor releases and Blueshell's series can lag
# Ghostty's (bluefin/zig.bst), so it has its own toolchain, a build-only
# dependency of tuna/blueshell.bst. Moved only by
# files/scripts/generate_blueshell_sources.py with that element.
kind: manual

sources:
- kind: tar
  (?):
  - arch == "x86_64":
      url: ziglang:download/0.16.0/zig-x86_64-linux-0.16.0.tar.xz
      ref: 70e49664a74374b48b51e6f3fdfbf437f6395d42509050588bd49abe52ba3d00
  - arch == "aarch64":
      url: ziglang:download/0.16.0/zig-aarch64-linux-0.16.0.tar.xz
      ref: ea4b09bfb22ec6f6c6ceac57ab63efb6b46e17ab08d21f69f3a48b38e1534f17

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm755 zig "%{install-root}%{bindir}/zig"
    mkdir -p "%{install-root}%{libdir}/zig"
    cp -a lib/* "%{install-root}%{libdir}/zig/"
