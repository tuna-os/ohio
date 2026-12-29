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
# - 0006 falls back to an icon that exists (chat-message-new-symbolic) when
#   the icon theme has neither goa-account-matrix nor goa-account; 0029 now
#   installs goa-account-matrix, so chat-message-new-symbolic is only the
#   fallback for builds without 0029.
# - 0007 refuses a whoami answer without a user id.
# - 0008 fixes 0007's test, which had no main loop for its fake server.
# - 0009 refreshes a short-lived token near its end rather than on every
#   GetAccessToken: MAS's tokens last five minutes, as long as the old
#   refresh margin.
# - 0010 deletes a Nextcloud account's app password on the server when the
#   account is removed (#358). It needs 0003 and no other patch. Written
#   here, not in the fork yet: add it to tuna/3.58 before the next export.
# - 0011 adds the protocol half of an OAuth sign-in to mail servers that
#   implement draft-ietf-mailmaint-oauth-public (#359). 0013's provider uses
#   it; here only its test is built. `just test-goa-providers` runs it. It
#   needs 0002 and 0005. Ohio's own until it lands in the fork, as 0010.
# - 0012 adds a library that finds the Matrix, mail, calendar, contacts and
#   Nextcloud services of one address (tuna-desktop
#   docs/design/accounts-sso.md, #1692). Nothing calls it yet. Written here
#   (#357): add it to the fork before the next export, or that drops it.
# - 0013 adds the OAuth mail provider on top of 0011 (#359), behind the
#   meson option mail_oauth. The option is off by default and stays off here,
#   so the image has no such provider; `just test-goa-providers` turns it on
#   for its goa-daemon test, and the project option goa_mail_oauth for a test
#   image that must not be published (docs/build.md). evolution-data-server
#   knows the provider type through Ohio's patch to it
#   (tuna/evolution-data-server.bst, #368).
#   Ohio's own until it lands in the fork, as 0010.
# - 0014 lets a sandboxed app get credentials only for accounts with a
#   feature it was granted, and refuses a caller it cannot identify (#361,
#   tuna-desktop docs/design/accounts-sso.md). Host processes are unaffected.
#   The grants are in /usr/share/goa-1.0/sandbox-grants.d; a file of the same
#   name in /etc/goa-1.0/sandbox-grants.d replaces one. An app id proves
#   nothing, so each grant has the key its publisher signs the Flatpak with
#   (GPGKey, as in a .flatpakrepo), and gpgv checks it: update the grant when
#   a publisher changes keys. `just test-goa-caller-filter` runs its tests,
#   and `just test-goa-caller-filter-flatpak` runs the published Lifafa
#   against it. It starts here, as 0005 and 0007 did: add it to tuna/3.58
#   before the next export. Drop it when apps use the accounts portal in
#   place of --talk-name=org.gnome.OnlineAccounts.
# - 0015 gives 0013's provider optional CalDAV and CardDAV addresses (#365):
#   the Calendar and Contacts interfaces, and the OAuth scopes and resource
#   values for them. It needs 0013 and is off in the image with it. Ohio's
#   own until it lands in the fork, as 0010.
# - 0016 makes 0013's provider register as "Tuna Accounts", the name that the
#   server's sign-in page shows (#387). The Matrix provider keeps its name.
#   Ohio's own until it lands in the fork, as 0010.
# - 0017 fixes two faults of a Matrix or OAuth mail sign-in that ends early:
#   the dialog waited for ever when it failed right after it began, and
#   Settings used freed memory when the person closed the dialog. Fixes of
#   0002 and 0013, so they go into the fork.
# - 0018 adds the client of tuta-helper, from the unofficial Tuta SDK
#   (#399): it keeps one helper and the session of a Tuta account. Its test
#   uses a fake helper; `just test-goa-providers` runs it. Ohio's own until
#   it lands in the fork, as 0010.
# - 0019 makes 0012's library name the Microsoft 365 provider ("ms_graph")
#   for outlook.com, hotmail.com and live.com addresses, and for domains
#   whose preferred MX host is Exchange Online's (#395). It needs 0012 and
#   goes into the fork with it. Nothing calls it yet.
# - 0020 adds an iCloud provider (#396): one app-specific password for mail,
#   calendar and contacts, behind the meson option icloud. The option is off
#   by default and stays off here until a real Apple Account has been checked;
#   `just test-goa-providers` turns it on for its tests, and the project option
#   goa_icloud for a test image that must not be published (docs/build.md).
#   evolution-data-server knows the type through Ohio's patch to it.
#   Ohio's own until it lands in the fork, as 0010.
# - 0021 adds the logic of an account group (#360): the plan of one
#   address's accounts from 0012's discovery, adding and removing them one at
#   a time, and the read-only Group property of an account, which goa-daemon
#   fills from its Group key. No dialog uses the logic yet, so only its test
#   builds it; `just test-goa-providers` runs it. It needs 0012. Not in the
#   fork yet: add it to tuna/3.58 before the next export.
# - 0022 makes 0012's library name the iCloud provider ("icloud") for
#   icloud.com, me.com and mac.com addresses, and only in a build that has
#   0020's provider (#396), and 0021's account group plan that provider in
#   place of the OAuth mail one. It needs 0012, 0020 and 0021, and goes into
#   the fork with them. Nothing calls it yet.
# - 0023 adds a "Tuta (unofficial)" provider on top of 0018 (#399), behind
#   the meson option tuta. The option is off by default and stays off here,
#   and there is no tuta-helper in the image; `just test-goa-providers` turns
#   it on for its goa-daemon and dialog tests, with a fake helper. Offering
#   the unofficial SDK is a maintainer's decision, after a security review.
#   It needs 0003 and 0018. Ohio's own until it lands in the fork, as 0010.
# - 0024 makes 0012's library name the Tuta provider ("tuta") for Tuta's own
#   mail domains, and only in a build that has 0023's provider (#399), and
#   0021's account group plan that provider in place of the OAuth mail one.
#   It needs 0012, 0021, 0022 and 0023, and goes into the fork with them.
#   Nothing calls it yet.
# - 0025 lets 0021's group run its members' own add flows (#360): Matrix,
#   the OAuth mail provider and Nextcloud fill their dialog from what
#   discovery found, the person still signs in there, and the account gets
#   the Group key, as a Microsoft 365 one does. A flow with a preset ends
#   with its error, so that the group can run it again. It builds 0021's
#   logic into the library. No dialog runs the group yet.
#   `just test-goa-providers` runs its tests, one of which drives the real
#   providers' dialogs. It needs 0002, 0012, 0013 and 0021. Not in the fork
#   yet: add it to tuna/3.58 before the next export.
# - 0026 lets apps use the mail of 0023's account (#399): the
#   org.gnome.OnlineAccounts.TunaTuta interface, whose one method runs an
#   allowed mail operation on the account's helper, so that no app gets the
#   session. A sandboxed app needs a mail grant (0014), and the account gets
#   a mail switch. All of it is off in the image with 0023: no meson option,
#   no interface. It needs 0014 and 0023. Ohio's own until it lands in the
#   fork, as 0010.
# - 0027 maps G_RESOLVER_ERROR_NOT_FOUND during Matrix discovery to
#   "Couldn't find that server" while keeping other G_RESOLVER_ERROR codes
#   (#461). Ohio's own until it lands in the fork, as 0010.
# - 0028 adds window.close() to the Matrix/OAuth loopback success page so
#   browsers with self-close enabled do not leave a callback tab behind
#   (#461). Ohio's own until it lands in the fork, as 0010.
# - 0029 installs goa-account-matrix.svg into hicolor/scalable/apps when
#   Matrix is enabled so get_provider_icon() resolves it instead of falling
#   back to chat-message-new-symbolic (#461). Ohio's own until it lands in
#   the fork, as 0010.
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
# GIO's TLS backend, for the fake https servers of 0012's test.
- gnome-build-meta.bst:sdk/glib-networking.bst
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
# gpgv, which goa-daemon runs (patch 0014).
- freedesktop-sdk.bst:components/gnupg.bst
- freedesktop-sdk.bst:components/keyutils.bst
- freedesktop-sdk.bst:components/krb5.bst

variables:
  goa-icloud: 'false'
  # GOA's Kerberos provider ("Enterprise Login" in Online Accounts) and
  # goa-identity-service. Upstream defaults this on; state it so a changed
  # default can't drop it silently (#116).
  meson-local: >-
    -Dkerberos=true
    -Dicloud=%{goa-icloud}
  # Test builds only (docs/build.md). The test scripts read the image's
  # options above by their indentation, so keep these deeper.
  (?):
  - goa_icloud == true:
      goa-icloud: 'true'
  - goa_mail_oauth == true:
      meson-local: >-
        -Dkerberos=true -Dmail_oauth=true -Dicloud=%{goa-icloud}

config:
  build-commands:
    (>):
    # The carried patches' own tests: fake servers on the loopback interface,
    # no display or session bus.
    - |
      meson test -C %{build-dir} --no-rebuild --print-errorlogs discovery matrix-auth
