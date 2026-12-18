kind: manual

# /etc/nsswitch.conf with `sss` added to passwd, group and shadow (#116), so
# SSSD directory users resolve through NSS.
#
# Only those three lines change; the rest is whatever the freedesktop-sdk glibc
# element ships, because the file is edited at build time with sed from the
# staged upstream copy. `sss` goes right after `files`, as in Fedora's
# authselect sssd profile. Local users are unaffected: with no sssd running,
# the sss module returns UNAVAIL and NSS moves on.
#
# pam_tuna: this repo has no pam_tuna element, so there is no ordering to
# keep. When it lands it must go before pam_sss in the PAM stacks
# (fprintd-system-auth.bst, password-auth.bst).
#
# Exit condition: drop once the image gains authselect.

public:
  bst:
    overlap-whitelist:
    - /etc/nsswitch.conf

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
# Staged in the build sandbox so the upstream file can be edited, and so this
# element wins the compose overlap.
- freedesktop-sdk.bst:bootstrap/glibc.bst

depends:
- freedesktop-sdk.bst:bootstrap/glibc.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    test -f "%{sysconfdir}/nsswitch.conf"
    install -Dm644 "%{sysconfdir}/nsswitch.conf" "%{install-root}%{sysconfdir}/nsswitch.conf"
    sed -i -E '/^(passwd|group|shadow):/ { /(^|[[:space:]])sss([[:space:]]|$)/! s/(^[a-z]+:[[:space:]]*files)/\1 sss/ }' \
      "%{install-root}%{sysconfdir}/nsswitch.conf"
    for db in passwd group shadow; do
      grep -Eq "^$db:[[:space:]]*files sss" "%{install-root}%{sysconfdir}/nsswitch.conf"
    done
