kind: manual
description: |
  talloc, Samba's hierarchical memory allocator. Built from the official Samba release tarball with waf, as a
  dependency of SSSD (#116).

sources:
- kind: tar
  url: samba_pub:talloc/talloc-2.6.0.tar.gz
  ref: 26e4cfaaf37ef924b453079fcc08ef5deb612caf6579b11fe29ebedd6f60d93d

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
