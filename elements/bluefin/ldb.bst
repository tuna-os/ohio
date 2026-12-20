kind: manual
description: |
  ldb, Samba's LDAP-like embedded database. Built from the official Samba release tarball with waf, as a
  dependency of SSSD (#116). The lmdb backend is off: SSSD's sysdb uses the tdb backend. popt and cmocka come
  from the tarball's third_party tree as private libraries.

sources:
- kind: tar
  url: samba_pub:ldb/ldb-2.9.2.tar.gz
  ref: d155884002c79dbb1c3d8642f8b1013f2e520b3aeefd6e96412adec5b8d6cbc0

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/python3.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- bluefin/talloc.bst
- bluefin/tdb.bst
- bluefin/tevent.bst

config:
  configure-commands:
  - |
    # ldb 2.9.2's lib/replace calls memset_explicit with a 4-argument signature
    # whenever it is detected, but glibc >= 2.43 (the SDK ships 2.44) provides the
    # C23 3-argument one. Skip the detection so the memset fallback is used.
    sed -i "s/CHECK_FUNCS('memset_s memset_explicit')/CHECK_FUNCS('memset_s')/" lib/replace/wscript
    grep -q "CHECK_FUNCS('memset_s')" lib/replace/wscript
    ./configure \
      --prefix=%{prefix} \
      --libdir=%{libdir} \
      --disable-python \
      --without-gettext \
      --without-ldb-lmdb \
      --bundled-libraries=cmocka,popt \
      --builtin-libraries=replace

  build-commands:
  - make

  install-commands:
  - make -j1 DESTDIR="%{install-root}" install
