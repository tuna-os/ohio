---
name: dakota-release
description: Stable promotion, image signing, digest locking, rollback, and release automation for Ohio.
metadata:
  context7-sources:
    - /sigstore/cosign
    - /bootc-dev/bootc
---

# Dakota Release and Promotion

Release workflows cross a cryptographic and security boundary. Stop for human approval before changing signing identities, token permissions, provenance, or promotion gates.

## When to Use

- Modifying `.github/workflows/promote-stable.yml`, `auto-promote-stable.yml` or `rollback-stable.yml`
- Auditing or updating cosign keyless OIDC signatures or SLSA build provenance attestations
- Managing image digest pinning, release receipts, or immutable tag promotion
- Managing the on-demand stable promotion flow or rollback procedures

## When NOT to Use

- Routine CI build or validation workflow updates → load `dakota-ci`
- Local container image builds or testing → load `dakota-image`
- PR review workflows → load `dakota-review`

## Core Process

For a [stable hotfix](../../../docs/stable-hotfix.md), build from the release branch. Publish from `testing` with `source_sha` and pass the same full `sha=` to both preflight and apply. Check the release tag and automatic stable ISO against the promoted SHA. A separate ISO dispatch is for approved recovery only.

1. **Trace Digest Flow**: Map the exact SHA/digest path from build receipt to the target publication tag.
2. **Verify Cryptographic Policy**: Confirm cosign certificate identity and issuer rules match repository policy.
3. **Lock Tested SHA**: Always pin and verify the tested source commit SHA; fail closed if upstream advanced during testing.
4. **Verify Image Coverage**: Inspect the actual promotion and rollback workflows independently. Both move one image, `ghcr.io/tuna-os/ohio` (their `IMAGE` variable); an image added to one must be added to the other.
5. **Human Gate**: Stop and obtain human confirmation before executing any production promotion, signing change, or tag rollback.

## Invariants

- **Branch Model**: `testing` is the default branch and integration trunk. Ohio has no `next` stream. Stable candidates are signed `build-ohio.yml` builds of `testing`, not commits from `main`. Promotion must neither move `main` nor require it to match the candidate; it compares image digests directly.
- **Manual Preflight**: `just release` dispatches `promote-stable.yml` on `testing` as a dry run (gates only, no tag moves), not a local simulation. `--apply` explicitly enables promotion. `sha=<full-40-character-SHA>` promotes a given signed build; malformed or repeated SHA arguments must fail before dispatch.
- **Promotion Gates**: Stable promotion runs the live ISO, plain install and LUKS install gates against the candidate digest, and enforces freshness locking, cosign verification, and digest-based copy. Do not add an e2e gate (`AGENTS.md` "Architecture invariants").
- **Cryptographic Anchoring**: Anchor `--certificate-identity-regexp` with `^...$` and restrict it strictly to the authorized publishing workflow and branch.
- **Digest-Based Promotion**: Promotion operates on immutable digests (`@sha256:...`) or tested source SHAs, never by re-resolving a mutable tag name.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Adding an e2e test gate to promotion makes stable safer." | Promotion occurs hours after build. Re-running e2e adds flakiness and delays security hotfixes. CI owns test gates during build. |
| "A regex without `^` and `$` is good enough for cosign identity." | Unanchored regular expressions allow malicious forks or subpaths to forge signatures. Always anchor with `^` and `$`. |
| "The rollback workflow covers every published image." | It covers the image in its `IMAGE` variable. Check it against promotion before claiming recovery of a new image. |

## Red Flags

- Pull requests targeting `main` instead of `testing`
- Adding testsuite e2e gates into `promote-stable.yml`
- Re-resolving mutable tags instead of copying by immutable digest
- Unanchored `--certificate-identity-regexp` in cosign verification commands
- Promoting a new release without human approval

## Verification

- [ ] All third-party release actions are pinned to 40-character commit SHAs
- [ ] Certificate identity regex is anchored with `^` and `$`
- [ ] Digest copy commands use skopeo/cosign without intermediate re-tagging
- [ ] Promotion and rollback cover the same image
- [ ] No Git branch update gates promotion or post-release verification; stable-digest checks and cleanup remain intact
- [ ] Human approval obtained before any release execution
- [ ] `python3 -m unittest scripts.test_stable_release scripts.test_auto_promote` passes offline; new tests are registered in the CI-facing `validate` recipe


## References

- [`.github/workflows/promote-stable.yml`](../../../.github/workflows/promote-stable.yml)
- [`.github/workflows/auto-promote-stable.yml`](../../../.github/workflows/auto-promote-stable.yml)
- [`scripts/auto_promote.py`](../../../scripts/auto_promote.py)
- [`scripts/test_stable_release.py`](../../../scripts/test_stable_release.py)
- [`.github/workflows/rollback-stable.yml`](../../../.github/workflows/rollback-stable.yml)
- [`docs/ci.md`](../../../docs/ci.md)
- [`SECURITY.md`](../../../SECURITY.md)
