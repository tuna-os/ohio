kind: autotools
description: |
  adcli, the Active Directory join and management tool that realmd and SSSD
  call for `realm join` (#116).

sources:
- kind: tar
  url: freedesktop_files:realmd/adcli/-/archive/0.9.2/adcli-0.9.2.tar.gz
  ref: 8839f425f3ca227cb8ddd71f8b20c5543f6eb869afaeefd7a0b6dcd6f2a26f37

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
# adcli's configure needs `rev` from util-linux.
- freedesktop-sdk.bst:components/util-linux.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/krb5.bst
- freedesktop-sdk.bst:components/cyrus-sasl.bst
- bluefin/openldap.bst

variables:
  # Merged-usr layout: keep adcli out of /usr/sbin (see nfs-utils.bst).
  conf-local: >-
    --sbindir=%{bindir}
    --disable-doc
