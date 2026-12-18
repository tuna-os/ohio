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
- `pam_mkhomedir.so` from Linux-PAM creates home directories for directory
  users. Ohio does not ship oddjob.

`scripts/system-proof.sh` checks that these binaries and libraries are present.

## Joining a domain

- Active Directory: `realm join --membership-software=adcli <domain>`.
- FreeIPA: point SSSD's `ipa` or `ldap` provider at the server. `realm join
  --membership-software=adcli` also works through FreeIPA's AD trust, without
  HBAC rules or certificate tracking. `freeipa-client` is not shipped, because
  of its Python stack.

SSSD itself is not in the image yet.
