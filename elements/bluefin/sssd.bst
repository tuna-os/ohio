kind: autotools
description: |
  SSSD, the System Security Services Daemon behind FreeIPA, Active Directory and LDAP logins, with sssd-kcm for
  the Kerberos credential cache (#116). The first sssd slice: the daemon, its providers and responders, the NSS
  and PAM modules, and the systemd units. Samba (winbind plugins and the AD PAC/idmap helpers), SELinux, libnl,
  the OIDC child, NFS idmap, sudo, autofs, Python bindings and man pages are off. FreeIPA clients use SSSD's ipa
  and ldap providers; ipa-client-install is a separate follow-up.

  SSSD's configure insists on nsupdate (BIND). BIND is not in the image, so configure runs against a stub and
  NSUPDATE_PATH is patched back to /usr/bin/nsupdate. Dynamic DNS updates need nsupdate installed to work.

  systemd.bst is a build dependency because configure reads systemd.pc, which systemd-libs.bst does not ship.
  Without it, SSSD builds without the systemd notify and socket activation support that its units rely on.

sources:
- kind: tar
  url: github_files:SSSD/sssd/releases/download/2.9.7/sssd-2.9.7.tar.gz
  ref: 6b5284a4d72b67c0897699794360d79e0f67461957e20273c2649f025e76c248

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/gettext.bst
- freedesktop-sdk.bst:components/systemd.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/c-ares.bst
- freedesktop-sdk.bst:components/cyrus-sasl.bst
- freedesktop-sdk.bst:components/dbus.bst
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/jansson.bst
- freedesktop-sdk.bst:components/keyutils.bst
- freedesktop-sdk.bst:components/krb5.bst
- freedesktop-sdk.bst:components/libunistring.bst
- freedesktop-sdk.bst:components/linux-pam-base.bst
- freedesktop-sdk.bst:components/openssl.bst
- freedesktop-sdk.bst:components/p11-kit.bst
- freedesktop-sdk.bst:bootstrap/pcre2.bst
- freedesktop-sdk.bst:components/popt.bst
- freedesktop-sdk.bst:components/systemd-libs.bst
- freedesktop-sdk.bst:components/util-linux.bst
- bluefin/openldap.bst
- bluefin/talloc.bst
- bluefin/tevent.bst
- bluefin/tdb.bst
- bluefin/ldb.bst
- bluefin/ding-libs.bst

variables:
  # Merged-usr layout: keep the daemons out of /usr/sbin (see nfs-utils.bst).
  conf-local: >-
    --sbindir=%{bindir}
    --disable-static
    --disable-nls
    --disable-cifs-idmap-plugin
    --disable-krb5-locator-plugin
    --with-initscript=systemd
    --with-systemdunitdir=%{indep-libdir}/systemd/system
    --with-systemdconfdir=%{sysconfdir}/systemd/system
    --with-pid-path=/run
    --with-os=fedora
    --with-nscd-conf=/etc/nscd.conf
    --without-samba
    --without-selinux
    --without-semanage
    --without-libnl
    --without-oidc-child
    --without-nfsv4-idmapd-plugin
    --without-python2-bindings
    --without-python3-bindings
    --without-manpages
    --without-sudo
    --without-autofs
    --with-kcm

config:
  configure-commands:
  - |
    mkdir -p "$PWD/nsupdate-stub"
    printf '#!/bin/sh\ncat >/dev/null\nexit 0\n' > "$PWD/nsupdate-stub/nsupdate"
    chmod +x "$PWD/nsupdate-stub/nsupdate"
    NSUPDATE="$PWD/nsupdate-stub/nsupdate" %{configure}
    # Point the compiled-in nsupdate path at the real location, not the stub.
    sed -i "s|^#define NSUPDATE_PATH .*|#define NSUPDATE_PATH \"%{bindir}/nsupdate\"|" config.h
    # Fail the build if the patch did not apply, rather than baking in the stub path.
    grep -q '^#define NSUPDATE_PATH "%{bindir}/nsupdate"$' config.h
    # Fail the build rather than ship an sssd without systemd support.
    grep -q '^#define HAVE_SYSTEMD 1$' config.h

  install-commands:
    (>):
    - install -Dm644 COPYING "%{install-root}%{datadir}/licenses/sssd/COPYING"
    # sssd.service is skipped until a domain is configured, and the responder
    # sockets are bound to it, so each one failed on every boot
    # (tuna-os/ohio#584). Give them the service's own conditions.
    - |
      for unit in nss pam pam-priv ssh; do
        dropin="%{install-root}%{indep-libdir}/systemd/system/sssd-$unit.socket.d"
        mkdir -p "$dropin"
        printf '%s\n' '[Unit]' \
          'ConditionPathExists=|/etc/sssd/sssd.conf' \
          'ConditionDirectoryNotEmpty=|/etc/sssd/conf.d/' > "$dropin/50-ohio-configured.conf"
      done
    # Runtime state (/var/lib/sss, /var/log/sssd) is created by the units; BuildStream stages /etc as defaults.
    - rm -rf "%{install-root}/var" "%{install-root}/run"
