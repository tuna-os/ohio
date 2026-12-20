kind: manual
description: |
  tdb, Samba's trivial key/value database. Built from the official Samba release tarball with waf, as a
  dependency of SSSD (#116).

sources:
- kind: tar
  url: samba_pub:tdb/tdb-1.4.16.tar.gz
  ref: 2e0482c4c8578f0b740bff6b849dbe8a0c79e601edbf4f8fe25f2bee58b98ec8

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/python3.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

config:
  configure-commands:
  - |
    ./configure \
      --prefix=%{prefix} \
      --libdir=%{libdir} \
      --disable-python \
      --without-gettext \
      --bundled-libraries=NONE \
      --builtin-libraries=replace

  build-commands:
  - make

  install-commands:
  - make -j1 DESTDIR="%{install-root}" install
