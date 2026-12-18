# Enterprise login

Directory logins go through SSSD and realmd, as on Fedora. A bootc image can't
install packages when someone joins a domain, so the image ships what the join
needs.

## What the image ships

- Kerberos client tools (`kinit`, `klist`, `kdestroy`) from `krb5`.
- OpenLDAP client libraries and tools (`bluefin/openldap.bst`).
- `adcli` for Active Directory joins (`bluefin/adcli.bst`).
- `realmd` for `realm join` and Settings > Users > Enterprise Login
  (`bluefin/realmd.bst`).
- GNOME Online Accounts with its Kerberos provider and
  `goa-identity-service` (`tuna/gnome-online-accounts.bst`, `-Dkerberos=true`).
- SSSD with `sssd-kcm` (`bluefin/sssd.bst`, 2.9.x) and its Samba support
  libraries (`talloc`, `tevent`, `tdb`, `ldb`) and `ding-libs`. SSSD is built
  without Samba, SELinux, sudo and autofs support. Dynamic DNS updates need
  `nsupdate`, which the image does not ship.
- `pam_mkhomedir.so` from Linux-PAM creates home directories for directory
  users. Ohio does not ship oddjob.

`scripts/system-proof.sh` checks that these binaries and libraries are present.

## Joining a domain

- Active Directory: `realm join --membership-software=adcli <domain>`.
- FreeIPA: point SSSD's `ipa` or `ldap` provider at the server. `realm join
  --membership-software=adcli` also works through FreeIPA's AD trust, without
  HBAC rules or certificate tracking. `freeipa-client` is not shipped, because
  of its Python stack.

## Not wired yet

The SSSD daemon and `pam_sss.so` are installed, but the image does not yet add
`pam_sss` to the PAM stacks (`system-auth`, `password-auth`, GDM) or `sss` to
`nsswitch.conf`, and there is no `authselect`. Until that lands, `realm join`
completes the join but directory users can't log in. The PAM stacks are
overridden as whole files (`bluefin/fprintd-system-auth.bst`,
`bluefin/password-auth.bst`), so the wiring has to change those and keep
`pam_tuna` ordering, which needs a maintainer decision.
