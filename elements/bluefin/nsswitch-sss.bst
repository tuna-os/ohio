kind: manual

# /etc/nsswitch.conf with `sss` added to passwd, group and shadow (#116), so
# SSSD directory users resolve through NSS.
#
# The hosts line gains nss-mdns before `resolve`: systemd-resolved's mDNS is off
# (network.bst), and `resolve [!UNAVAIL=return]` would end a .local lookup
# before avahi is asked. With no avahi running, nss-mdns returns UNAVAIL and the
# lookup continues. `[NOTFOUND=return]` ends the lookup for a .local name avahi
# does not know, so `files` (/etc/hosts) and `myhostname` move ahead of it; in
# the factory line they follow `resolve`, which answers from both itself.
#
# The base is systemd's factory nsswitch.conf; passwd, group and shadow gain
# `sss` after `files`, as in Fedora's authselect sssd profile. Local users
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
    - /usr/share/factory/etc/nsswitch.conf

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
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/nss-mdns.bst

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
    sed -i -E '/^hosts:/ s/[[:space:]]resolve \[!UNAVAIL=return\] files myhostname([[:space:]]|$)/ files myhostname mdns4_minimal [NOTFOUND=return] resolve [!UNAVAIL=return]\1/' \
      "%{install-root}%{sysconfdir}/nsswitch.conf"
    for db in passwd group shadow; do
      grep -Eq "^$db:[[:space:]]*files sss" "%{install-root}%{sysconfdir}/nsswitch.conf" || {
        echo "nsswitch.conf: $db lacks 'files sss'; generated file:" >&2
        cat "%{install-root}%{sysconfdir}/nsswitch.conf" >&2
        exit 1
      }
    done
    grep -Eq '^hosts:.* files myhostname mdns4_minimal \[NOTFOUND=return\] resolve ' "%{install-root}%{sysconfdir}/nsswitch.conf" || {
      echo "nsswitch.conf: hosts lacks 'files myhostname mdns4_minimal [NOTFOUND=return] resolve'; generated file:" >&2
      cat "%{install-root}%{sysconfdir}/nsswitch.conf" >&2
      exit 1
    }
    # tmpfiles.d copies the factory file when /etc has none (a switch or a
    # reset), so it has to be the same one (tuna-os/ohio#594).
    install -Dm644 "%{install-root}%{sysconfdir}/nsswitch.conf" "%{install-root}$src"
    # The reference copy that tuna/nsswitch-migrate.bst restores on a machine
    # left with the stock file.
    install -Dm644 "%{install-root}%{sysconfdir}/nsswitch.conf" "%{install-root}%{datadir}/ohio/nsswitch.conf"
