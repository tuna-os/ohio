kind: autotools
description: |
  OpenLDAP client libraries (libldap, liblber) and tools (ldapsearch and
  friends), for SSSD, adcli and realmd enterprise logins (#116). Built with
  Cyrus SASL for GSSAPI binds. The slapd server is not built.

sources:
- kind: tar
  url: openldap:openldap-2.6.10.tgz
  ref: c065f04aad42737aebd60b2fe4939704ac844266bc0aeaa1609f0cad987be516

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
# The man page install pipes each page through soelim, which comes from groff.
- freedesktop-sdk.bst:components/groff.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/openssl.bst
- freedesktop-sdk.bst:components/cyrus-sasl.bst

variables:
  # Merged-usr layout: keep binaries out of /usr/sbin (see nfs-utils.bst).
  conf-local: >-
    --sbindir=%{bindir}
    --disable-slapd
    --disable-slurpd
    --disable-static
    --enable-ipv6
    --with-tls=openssl
    --with-cyrus-sasl
    --disable-balanced
    --disable-dynamic-backends

config:
  install-commands:
    (>):
    - install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/openldap/LICENSE"
    # Only the client configuration; BuildStream stages /etc as image defaults.
    - rm -rf "%{install-root}/var"
