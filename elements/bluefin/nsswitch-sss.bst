kind: manual

# /etc/nsswitch.conf with `sss` added to passwd, group and shadow (#116), so
# SSSD directory users resolve through NSS.
#
# The base is systemd's factory nsswitch.conf; only passwd, group and shadow
# gain `sss` after `files`, as in Fedora's authselect sssd profile. Local users
# are unaffected: with no sssd running, the sss module returns UNAVAIL and NSS
# moves on.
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
# sandbox-tools has only bash and coreutils; the install commands also call
# grep and sed.
- freedesktop-sdk.bst:components/grep.bst
- freedesktop-sdk.bst:components/sed.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
# Staged in the build sandbox for systemd's factory nsswitch.conf, and so this
# element wins the compose overlap.
- freedesktop-sdk.bst:components/systemd.bst

depends:
- freedesktop-sdk.bst:bootstrap/glibc.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    src="%{datadir}/factory/etc/nsswitch.conf"
    test -f "$src" || { echo "missing $src" >&2; exit 1; }
    install -Dm644 "$src" "%{install-root}%{sysconfdir}/nsswitch.conf"
    sed -i -E '/^(passwd|group|shadow):/ { /(^|[[:space:]])sss([[:space:]]|$)/! s/(^[a-z]+:[[:space:]]*files)/\1 sss/ }' \
      "%{install-root}%{sysconfdir}/nsswitch.conf"
    for db in passwd group shadow; do
      grep -Eq "^$db:[[:space:]]*files sss" "%{install-root}%{sysconfdir}/nsswitch.conf" || {
        echo "nsswitch.conf: $db lacks 'files sss'; generated file:" >&2
        cat "%{install-root}%{sysconfdir}/nsswitch.conf" >&2
        exit 1
      }
    done
