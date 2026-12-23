# Overrides gnome-build-meta's core-deps/gnome-online-accounts.bst (see the
# junction in elements/gnome-build-meta.bst): the same 3.58.1 release with
# the patches Ohio carries from tuna-os/gnome-online-accounts (branch
# tuna/3.58, exported with `git format-patch 3.58.1..tuna/3.58`), in
# patches/gnome-online-accounts/:
#
# - 0001 seeds the PKCE code_verifier from getrandom() instead of time(NULL)
#   (GOA#468). Submitted upstream; drop it when the release Ohio builds has
#   the fix.
# - 0002 adds the Matrix provider and the org.gnome.OnlineAccounts.Matrix
#   interface (tuna-desktop docs/design/accounts-collab-office.md, #1546).
#   Carried permanently: upstream GOA keeps providers to core GNOME apps.
# - 0003 lets a provider revoke its tokens before Account.Remove deletes
#   the account's configuration and credentials, which 0002 needs.
# - 0004 adds the fork's goa-daemon end-to-end test for the Matrix provider
#   (files under tuna/ only; not built or installed).
# - 0005 makes the Matrix provider accept only https endpoints from a
#   homeserver, or plain http on a loopback address the person typed.
# - 0006 falls back to an icon that exists (chat-message-new-symbolic): no
#   icon theme has goa-account-matrix or goa-account.
# - 0007 refuses a whoami answer without a user id.
# - 0008 fixes 0007's test, which had no main loop for its fake server.
# - 0009 refreshes a short-lived token near its end rather than on every
#   GetAccessToken: MAS's tokens last five minutes, as long as the old
#   refresh margin.
# - 0010 deletes a Nextcloud account's app password on the server when the
#   account is removed (#358). It needs 0003 and no other patch. Written
#   here, not in the fork yet: add it to tuna/3.58 before the next export.
# - 0011 adds the protocol half of an OAuth sign-in to mail servers that
#   implement draft-ietf-mailmaint-oauth-public (#359). Only its test is
#   built from it, so no provider appears; `just test-goa-providers` runs it.
#   It needs 0002 and 0005. Ohio's own until it lands in the fork, as 0010.
# - 0012 lets a sandboxed app get credentials only for accounts with a
#   feature it was granted, and refuses a caller it cannot identify (#361,
#   tuna-desktop docs/design/accounts-sso.md). Host processes are unaffected.
#   The grants are in /usr/share/goa-1.0/sandbox-grants.d; a file of the same
#   name in /etc/goa-1.0/sandbox-grants.d replaces one. An app id proves
#   nothing, so each grant has the key its publisher signs the Flatpak with
#   (GPGKey, as in a .flatpakrepo), and gpgv checks it: update the grant when
#   a publisher changes keys. `just test-goa-caller-filter` runs its tests. It starts here, as 0005 and 0007
#   did: add it to tuna/3.58 before the next export. Drop it when apps use the
#   accounts portal in place of --talk-name=org.gnome.OnlineAccounts.
#
# 0005 and 0007 were Ohio's own 0004 and 0005 (#89, #93, for #81), now in
# the fork. 0006, 0008 and 0009 came out of the Matrix account journey in
# an Ohio VM (tuna-desktop docs/accounts-matrix-journey.md, #1546) and
# landed in the fork with tuna-os/gnome-online-accounts#2.
#
# Keep the source and dependencies in step with upstream's element; when
# gnome-build-meta moves GOA to a new release, rebase tuna/3.58 onto it in
# the fork and export the patches again. The build tools are
# freedesktop-sdk's meson stack in place of GNOME's recc wrapper.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:gnome-online-accounts/3.58/gnome-online-accounts-3.58.1.tar.xz
  ref: 9ec1900cc51409c2067c07c828c10be06fe3bf68d2999bb72d7d5ed325ed9bbc
- kind: patch_queue
  path: patches/gnome-online-accounts

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- gnome-build-meta.bst:sdk/gi-docgen.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst
- gnome-build-meta.bst:sdk/vala.bst
- freedesktop-sdk.bst:components/docbook-xsl.bst
- freedesktop-sdk.bst:components/libxslt.bst

depends:
- gnome-build-meta.bst:core-deps/librest.bst
- gnome-build-meta.bst:sdk/gcr.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/json-glib.bst
- gnome-build-meta.bst:sdk/libsecret.bst
- gnome-build-meta.bst:sdk/libsoup.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
# gpgv, which goa-daemon runs (patch 0012).
- freedesktop-sdk.bst:components/gnupg.bst
- freedesktop-sdk.bst:components/keyutils.bst
- freedesktop-sdk.bst:components/krb5.bst

variables:
  # GOA's Kerberos provider ("Enterprise Login" in Online Accounts) and
  # goa-identity-service. Upstream defaults this on; state it so a changed
  # default can't drop it silently (#116).
  meson-local: >-
    -Dkerberos=true
