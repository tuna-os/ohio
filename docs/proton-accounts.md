# Proton in Online Accounts

Status: **Proposed. A maintainer decides.** Nothing here is built, and Ohio
ships no Proton code. Tracked in
[#397](https://github.com/tuna-os/ohio/issues/397).

The question is whether Settings should offer a "Proton" account that uses
[proton-unofficial-sdk](https://github.com/tuna-os/proton-unofficial-sdk) (the
SDK), and if so, which program holds the session.

## Recommendation

1. **Ship nothing in the image yet.** The SDK has passed no live test
   ([live testing](https://github.com/tuna-os/proton-unofficial-sdk/blob/main/docs/live-testing.md)).
   A person has to run it, because Proton's CAPTCHA stops an unattended
   sign-in. Run it on a free account too: whether the API works on free plans
   is unknown.
2. **Keep what works today.** Lifafa's own Proton account stays, and so does
   Bridge.
3. **If the live test passes and a maintainer accepts the
   [terms risk](#terms), build a session service of its own**, outside Ohio,
   and an Online Accounts entry labelled "Proton (unofficial)", off by default
   until a [security review](#security-review) passes.
4. **Start with mail in Lifafa.** Add contacts, then calendars, only as the SDK
   gains what they need.

## Options

| | Bridge | GOA OAuth mail provider | Unofficial SDK |
|---|---|---|---|
| Supported by Proton | Yes | No | No |
| Plans | Paid only ([Proton](https://proton.me/support/imap-smtp-and-pop3-setup)) | - | Free plans untested |
| Works with Proton | Yes | No | Not yet shown against a live account |
| Mail | IMAP and SMTP on this computer | IMAP and SMTP with OAuth | The SDK's own requests, so only apps written for it |
| Contacts and calendars in GNOME apps | No | CalDAV and CardDAV | Needs a new evolution-data-server backend |
| Who holds the secret | Bridge; apps get a password it generates | goa-daemon | A service of ours |

- **Bridge** is the only supported way. It is a separate program the person
  installs and signs in to, and it gives mail only. An Online Accounts entry
  for it would save little over Lifafa's "Proton Mail (Bridge)" provider.
- **The OAuth mail provider** (`patches/gnome-online-accounts/0013`) is for
  servers that implement
  [draft-ietf-mailmaint-oauth-public](https://datatracker.ietf.org/doc/html/draft-ietf-mailmaint-oauth-public-08).
  Proton's mail is end-to-end encrypted and reached through its own API, or
  through Bridge, so this provider cannot serve it. What carries over is its
  method: a provider behind a meson option that is off by default, and the
  per-app grants of patch `0014`.
- **The SDK** is the only option that signs in once, inside Settings, without a
  second program from Proton. It costs a service, a provider and, for GNOME's
  apps, a backend, all ours to maintain.

## Session owner

Proton replaces the refresh token on every refresh, and the old one stops
working. The SDK returns the session with each reply, and the caller must save
it before reading the result
([sessions](https://github.com/tuna-os/proton-unofficial-sdk#sessions-and-token-rotation)).
So one process must own each session and run its requests one at a time.

| Owner | For | Against |
|---|---|---|
| goa-daemon | Already owns account secrets and removal | Its interfaces hand tokens to apps; it would carry a Go helper and Proton's request handling inside our GOA fork |
| [tuna-identityd](https://github.com/tuna-os/tuna-desktop/tree/main/crates/identityd) | Already a per-user D-Bus service that uses a GOA account | It exists for the Matrix identity key and is Rust; Proton mail parsing in the same process would put that key next to untrusted input |
| **A new per-user service (recommended)** | One job; written in Go on the SDK's package; can live in the SDK's repository and serve other distributions | One more service to build and review |

The service should:

- keep the session in the Secret Service and save each rotated session before
  it answers;
- take the SDK's request without its `session` field, add the session, and
  remove it from the reply, so that Lifafa's existing calls keep their shape
  and no app sees a token or the mailbox passphrase (`key_pass`);
- keep `login` and `revoke` for the Online Accounts provider. goa-daemon calls
  `revoke` when the account is removed, as patch `0003` allows, and removal
  must still finish when Proton cannot be reached;
- decide who may call it as patch `0014` does: a Flatpak app needs a grant and
  its publisher's signature, and a caller that cannot be identified is refused.
  Access to the service is access to read and send the person's mail. Native
  processes of the same user stay outside the boundary, as in Tuna Desktop's
  [ADR 0010](https://github.com/tuna-os/tuna-desktop/blob/main/docs/adr/0010-same-uid-trusted-identity.md).

The Online Accounts entry signs in with the password, authenticator code,
mailbox password and Proton's verification page, which the SDK documents for an
embedded WebKit view. It must **not** export the
`org.gnome.OnlineAccounts.Mail` interface: that describes IMAP and SMTP
servers, and a Proton account has none. A program that reads the interface
whatever the provider type would treat the account as IMAP and SMTP; Geary
does so when the interface names both hosts
([`is_valid_goa_account`](https://gitlab.gnome.org/GNOME/geary/-/blob/main/src/client/accounts/accounts-manager.vala)).
Evolution ignores a provider type that evolution-data-server does not know, so
Evolution, Contacts and Calendar get nothing from the new entry until
evolution-data-server [supports it](#contacts-calendars-and-addresses).

An account already in Lifafa keeps working unchanged. Moving it to Settings is
the person's choice: signing in again there is simplest. A one-time handover of
Lifafa's session is possible, but Lifafa must delete its copy, or the two will
sign each other out.

## Terms

The SDK is not affiliated with Proton. Proton's
[Terms of Service](https://proton.me/legal/terms) (§2.10, last modified
December 14, 2026) allow automated access only while the traffic stays
"indistinguishable from the standard client behavior of human users". Proton
may block or limit other traffic, at its own discretion, and lists unauthorized
activity as a reason to suspend an account. The risk falls on the person's
account, not on TunaOS.

Lifafa asks a person to pick this per app. In Settings, the system offers it
and syncs in the background, to every Ohio user. So:

- the entry says "unofficial" and, before sign-in, that Proton may block it;
- the client keeps identifying itself as a third-party client
  (`x-pm-appversion: Other`), and nothing works around the CAPTCHA;
- Bridge is named beside it as Proton's supported way.

Whether this is acceptable is the maintainer's call.

## Polling

Proton gives third-party clients no push channel. The SDK's limit is Bridge's
rate, one `events` poll every 20 seconds plus jitter
([watching an account](https://github.com/tuna-os/proton-unofficial-sdk#watching-an-account)).

- Only the service polls, once per account, however many apps watch.
- Poll no more often than once a minute, a third of Bridge's rate, and only
  while an app is watching.
- Back off on `transport_failed` and `timeout`. Stop on `session_revoked` or
  `session_invalid` and ask the person to sign in again.
- `contacts_sync` makes one request per contact and has no incremental mode.
  Do not run it on the mail timer: run it rarely and paced, until the SDK can
  sync contacts from the event log.

## Contacts, calendars and addresses

- The SDK reads contacts (`contacts_sync`, not in a release as of 0.1.6) and
  has no calendar operations
  ([tuna-os/proton-unofficial-sdk#119](https://github.com/tuna-os/proton-unofficial-sdk/issues/119)).
  GNOME's apps need a read-only evolution-data-server backend that asks the
  service; CardDAV and CalDAV do not apply. evolution-data-server also has to
  map the new provider type to that backend, or it creates nothing for the
  account, as `patches/evolution-data-server/0001` does for the OAuth mail
  provider. Once the type is mapped, it makes mail sources from any `Mail`
  interface, another reason not to export one.
- "Add an account by address"
  ([#360](https://github.com/tuna-os/ohio/issues/360)) can send `proton.me`,
  `protonmail.com` and `pm.me` to this entry by name. A person's own domain is
  at Proton when its MX records are `mail.protonmail.ch` or
  `mailsec.protonmail.ch`, as those three domains' are. Match the whole host
  name. MX records only choose which entry to offer, and unsigned DNS can be
  forged, so the person confirms before typing a password.

## Security review

The review must cover, at least:

- password, authenticator code and mailbox password handling in the dialog and
  over D-Bus, with nothing logged;
- the verification web view: origin checks and no stored cookies;
- the service's caller checks, and that no reply carries the session;
- session storage, rotation when a save fails, and server-side logout;
- the new Go dependency tree in the image, pinned and vendored, and how
  security fixes reach a release. The SDK is GPL-3.0-or-later.

## Order of work

1. Live test, including a free plan
   ([tuna-os/proton-unofficial-sdk#3](https://github.com/tuna-os/proton-unofficial-sdk/issues/3)).
2. Maintainer's decision on the [terms](#terms) and on this design.
3. The session service, then Lifafa's use of it.
4. The Online Accounts provider in
   [tuna-os/gnome-online-accounts](https://github.com/tuna-os/gnome-online-accounts),
   then its export into Ohio, off by default.
5. Security review, then turn it on.
6. Contacts, then calendars.
