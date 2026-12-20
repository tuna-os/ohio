kind: autotools
description: |
  realmd, the D-Bus service behind `realm join` and Settings > Users >
  Enterprise Login. It installs missing packages through PackageKit on other
  distributions, which a bootc image can't do, so the image ships it and the
  tools it drives (adcli, krb5, OpenLDAP) up front (#116).

sources:
- kind: tar
  url: freedesktop_files:realmd/realmd/-/archive/0.17.1/realmd-0.17.1.tar.gz
  ref: e8b51d5918418e9dc55006f0371831ab841f00a065baf2d001b6b5245f24a532

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/gettext.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/polkit.bst
- freedesktop-sdk.bst:components/krb5.bst
- freedesktop-sdk.bst:components/systemd.bst
- bluefin/openldap.bst
- bluefin/adcli.bst

variables:
  # The distro defaults follow Fedora. Its sssd and winbind login commands
  # call authselect, so the sssd element has to supply the PAM wiring.
  conf-local: >-
    --disable-doc
    --with-distro=redhat
    --with-systemd-unit-dir=%{indep-libdir}/systemd/system
