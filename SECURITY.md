# Security Policy

Ohio is [Bluefin Dakota](https://github.com/projectbluefin/dakota) with Tuna
Desktop in place of GNOME Shell. This file covers Ohio's images. Dakota's own
policy is in `projectbluefin/dakota`.

## Supported Versions

| Image | Supported |
|---|---|
| `ghcr.io/tuna-os/ohio:stable` | yes |
| `ghcr.io/tuna-os/ohio:testing` (also `:latest`) | yes |
| Older dated tags and commit-SHA tags | no |

Ohio is pre-alpha. Security fixes go into `:testing` first and reach
`:stable` with the next promotion.

## Reporting a Vulnerability

Do **not** open a public issue, pull request or discussion for a
vulnerability.

Report it privately through this repository's
[security advisories](https://github.com/tuna-os/ohio/security/advisories):
select **Report a vulnerability**. Include:

- what the vulnerability is and what an attacker can do with it;
- the image tag or digest, or the commit, that you tested;
- the steps to reproduce it.

If the vulnerability is also in Dakota (for example, in an element that Ohio
takes from Dakota unchanged), report it to
[`projectbluefin/dakota`](https://github.com/projectbluefin/dakota/security)
as well, so that Dakota can fix it too.

## Supply Chain Security

[build-ohio](.github/workflows/build-ohio.yml) signs each image digest with a
keyless cosign signature. [promote-stable](.github/workflows/promote-stable.yml)
copies a signed digest to `:stable` without a rebuild, so the same signature
covers `:stable`.

Verify the image signature (this needs cosign 3.0 or later; cosign 2.x reports
"no signatures found"):

```bash
cosign verify ghcr.io/tuna-os/ohio:stable \
  --certificate-identity-regexp '^https://github\.com/tuna-os/ohio/\.github/workflows/build-ohio\.yml@refs/heads/testing$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Use `:testing` in place of `:stable` to verify the daily build.
