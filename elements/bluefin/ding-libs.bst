kind: autotools
description: |
  ding-libs, the SSSD project's helper libraries (libdhash, libini_config, libcollection, libpath_utils,
  libref_array, libbasicobjects). SSSD's configure requires dhash and ini_config, so they come first (#116).

sources:
- kind: tar
  url: github_files:SSSD/ding-libs/releases/download/0.6.2/ding-libs-0.6.2.tar.gz
  ref: e5f07f34f5921bcb5ccccfe3751c28497879a6451cd7b395e99e24d9b5728e8d

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
