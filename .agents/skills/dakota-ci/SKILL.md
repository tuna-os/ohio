---
name: dakota-ci
description: Diagnose or change Ohio's PR gates, validation, build, publish, live ISO, install-test, and cache workflows.
metadata:
  context7-sources:
    - /apache/buildstream
---

# Dakota CI

Workflow YAML in `.github/workflows/` is the current source of truth. Do not rely on historical runbooks when the workflow says something different.

## When to Use

- Modifying or debugging GitHub Actions workflows in `.github/workflows/`
- Diagnosing runner startup, syntax, matrix, or permission failures
- Changing build, publish, or validation triggers and artifact flows
- Investigating remote CAS caching or remote execution integration

## When NOT to Use

- Stable promotion, image signing, cosign attestation, or rollback → load `dakota-release`
- BST element syntax or internal build errors → load `dakota-buildstream`
- Reviewing PRs and issue management → load `dakota-review`

## Core Process

1. **Route the Workflow**: Identify the failing workflow:
   - `test.yml`: PR gates (shellcheck, yamllint, actionlint, Renovate config, `.bst` lint, `just` parsing)
   - `validate.yml`: PR BuildStream graph gate (`just validate`)
   - `build-ohio.yml`: Daily multi-runner build on tuna-os/bst-ci; publishes and signs `ghcr.io/tuna-os/ohio`
   - `build-iso.yml`: Live ISO and its boot gate
   - `test-plain-install.yml` / `test-luks-install.yml`: Install from the ISO and boot the installed system

   `docs/ci.md` lists every workflow. Dakota's `build.yml` and the other workflows it names as disabled need projectbluefin's runners; do not enable them. Ohio has no `publish.yml`, `build-aarch64.yml`, `e2e.yml` or `daily-iso.yml`.
2. **Inspect at Run SHA**: Read the workflow YAML at the exact commit that executed.
3. **Isolate Root Cause**: Distinguish syntax/permission failure (zero jobs run), source fetch failure, remote CAS cache failure, or BST compilation error.
4. **Enforce Least Privilege**: Ensure workflow caller permissions strictly match what reusable workflows demand.
5. **Validate Locally**: Run `just validate` before submitting.


## Invariants

- **Third-Party Actions**: Pin all third-party actions to full 40-character commit SHAs with an inline version comment. `projectbluefin/actions@v1` is an intentional managed-tag exception.
- **One Build Publishes and Signs**: `build-ohio.yml` builds the image in `build_final` and signs the pushed digest in `sign_final`. A digest that `sign_final` did not sign is not a promotion candidate.
- **Atomic Matrices**: Do not cancel or serialize matrix siblings (the parallel dependency chunks of `build-ohio.yml`) without explicit human approval.
- **Truth in Reporting**: Never report CI as green while workflows are pending, queued, or skipped.
- **A Failed Track Freezes One Pin Silently**: `track-bst-sources.yml` tolerates per-element failures — the element keeps its current pin, `update_sources.py` restores its file, and the bundle PR lists it under "Not updated" while every other element ships. Nothing else advances that pin, so an obsolete local patch can stall an element for weeks. When a bundled source update lands, check the bundle PR's "Not updated" table; reconcile the patch (refresh it, or delete it when upstream adopted its content) instead of waiting for the next run.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I will run a test against the published `:testing` image on PRs to catch regressions earlier." | PRs do not push images to GHCR. A test against a public tag tests an earlier build, not the PR. |
| "A commit SHA is overkill; a version tag like `@v2` is fine." | Tags are mutable. Security policy requires 40-character commit SHAs for third-party actions. |
| "CI is basically green, only one matrix variant is still running." | All matrix siblings must complete. Partial runs leave broken variant pairs. |

## Red Flags

- Unpinned third-party actions (using `@v1`, `@main` instead of SHA)
- Making a pull-request check depend on a published image tag
- Modifying promotion gates in `promote-stable.yml` or `auto-promote-stable.yml` (load `dakota-release`)
- Asserting CI passed when checks are still in progress

## Verification

- [ ] `just validate` passes

- [ ] All modified workflow files pass YAML linting and schema validation
- [ ] Third-party actions are pinned to full commit SHAs with version comments
- [ ] PR description specifies local checks run vs CI status

## References

- [`docs/ci.md`](../../../docs/ci.md)
- [`.github/workflows/`](../../../.github/workflows/)
- [`Justfile`](../../../Justfile)
