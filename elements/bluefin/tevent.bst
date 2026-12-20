kind: manual
description: |
  tevent, Samba's event loop library. Built from the official Samba release tarball with waf, as a
  dependency of SSSD (#116).

sources:
- kind: tar
  url: samba_pub:tevent/tevent-0.17.4.tar.gz
  ref: ffe5eff04c26fba4f710942635a4e520f9000c96cf1ad0c7cab16a516d93c852

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/python3.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- bluefin/talloc.bst

config:
  configure-commands:
  - |
    ./configure \
      --prefix=%{prefix} \
      --libdir=%{libdir} \
      --disable-python \
      --without-gettext \
      --bundled-libraries=cmocka \
      --builtin-libraries=replace

  build-commands:
  - make

  install-commands:
  - make -j1 DESTDIR="%{install-root}" install
  - rm -rf "%{install-root}%{libdir}/tevent"
