# Ohio agent guide

Ohio is TunaOS's bootc OCI desktop image, forked from Project Bluefin's Dakota
and assembled from source with BuildStream 2. Ohio replaces GNOME Shell with
Tuna Desktop. This is not the RPM-based Bluefin build: do not use `dnf`,
`rpm-ostree`, COPRs, Containerfile package overlays, or post-build package
installation. Make image changes through BST elements.

Project skills live in `.agents/skills/` and are discovered by Pi and GitHub
Copilot. Load only the skill matching the task; do not read every skill.

## Factory model invariants

- **Scoped Documentation**: Correct durable, task-relevant guidance when the work reveals an error or missing constraint. Do not manufacture documentation changes for every session or expand a read-only task into writes. Preparing changes does not authorize committing or publishing them.
- **Docs Are the Model**: Skills and documentation are evergreen operating procedures. Never append dated session logs (`2026-08-01: we found X`), running issue numbers, or resolved checklists. Codify learnings as timeless architectural invariants and failure modes.
- **Documentation Freshness**: Verify external syntax against current official documentation and cite the source when updating guidance. Context7 is optional when available; direct official documentation is equally valid. Do not require unavailable tools.

## Skill routing

| Task / Domain | Skill to Load |
|---|---|
| BST elements, junctions, patches, or build graph errors | `dakota-buildstream` |
| GitHub Actions workflows, matrix builds, CI publication | `dakota-ci` |
| GNOME Shell extensions, ESM modules, dconf defaults | `dakota-extensions` |
| Task-relevant documentation corrections and skill audits | `dakota-factory` |
| OCI layer composition, boot testing, VM checks, OTA | `dakota-image` |
| Native Go, Rust, Zig, C, or binary packaging in BST | `dakota-packaging` |
| Stable promotion, image signing, cosign, rollback | `dakota-release` |
| Reviewing PRs, triage, user-donated reports, labels | `dakota-review` |
| End-user recipes in `files/just-overrides/default.just` | `dakota-ujust` |
| Host Homebrew prefix, GCC/Make invariants, services | `dakota-workstation` |

## Non-negotiable safety

- **Never write to any `ublue-os/*` repository.** No issues, comments, PRs,
  forks, dispatches, webhooks, or automated reports. Ask the human to report
  upstream manually.
- Do not post GitHub comments, reviews, or edit PR bodies unless explicitly
  asked. When asked, post at most one combined comment and do not restate UI
  status.
- Never expose secrets or weaken signing, provenance, or supply-chain checks.
- Never push directly to `main` or `testing`. Work on a feature branch and leave
  final approval and merge to a human.

## Standing order: fix it upstream

Work towards an Ohio with no workarounds. When something breaks, fix it where
it is broken, not where Ohio notices it.

- Find the project that owns the bug first. A patch, `sed` on a built file,
  override, pin-back or special case in Ohio is a workaround, even when it is
  small.
- Prepare the fix for that project and take it through that project's own
  process. In `tuna-os/*`, open the pull request. For other projects, give the
  human the finished patch and text to send, unless they told you to send it.
  `ublue-os/*` stays off limits (see above).
- Carry a workaround only when users need it before upstream can ship the fix.
  Write next to it what is wrong, a link to the upstream issue or change, and
  the condition that removes it; patches use the header in `docs/patches.md`.
- When you touch an element or bump its source, check whether its workarounds
  are still needed, and remove those that are not in the same change.
- Never count a workaround as the fix: the work is done when upstream has it
  and Ohio's copy is gone.

## Sources of truth

1. Read the file being changed and its callers before editing it.
2. Use the relevant `.agents/skills/` package for task-specific guidance.
3. Treat workflows, elements, the Justfile, and tests as current truth; prose
   that disagrees with executable configuration is stale.
4. Verify external syntax and behavior in current official documentation before
   changing BuildStream, bootc, GitHub Actions, cosign, or skopeo usage.
5. Preserve useful knowledge by correcting existing guidance. Do not append
   dated session notes, changelogs, or mandatory “lessons learned” entries.

## Development workflow

- Branch from `upstream/testing`. Ohio has no `next` stream.
- Push PR branches to `upstream`, never a personal fork.
- Run `just --list` before inventing maintenance commands. Add a Justfile recipe
  when a repeatable repository operation has no existing entry.
- Run `just validate` for BST or image changes. Use the narrowest additional
  check that exercises the change; CI performs full image verification.
- Before claiming completion, inspect the diff and report the checks actually
  run. Do not claim CI is green while runs are pending or failing.

## Architecture invariants

- BuildStream elements are the only package/build mechanism.
- OCI filesystem-producing layers use `kind: compose`; `kind: stack` only
  aggregates dependencies and produces no filesystem output.
- Rust crate dependencies use `kind: cargo2` (`url: crates:crates`) tracked
  directly via `just bst source track <element>.bst`.
- Patch junctions through `patch_queue`; do not edit staged junction contents.
- Keep install commands deterministic: no network access, timestamps, hostname,
  user identity, or mutable branch refs.
- Internal `projectbluefin/actions@v1` references are managed tags. Pin other
  third-party actions to full commit SHAs with a version comment.
- `main` is the stable-release bookmark. Do not add an e2e gate to stable
  promotion; preserve freshness locking, cosign verification, and digest checks.

## Stable promotion (Ohio)

The owner gave standing approval for promoting `testing` to `:stable`.
`auto-promote-stable.yml` does it through `promote-stable.yml` with the full
gates (live ISO, plain install, LUKS install); see `docs/ci.md` "Automatic
stable promotion". Never weaken those gates or the soak, and keep
`rollback-stable.yml` working.

## Human decision gates

Stop and ask before:

- architecture or new-subsystem decisions;
- user-visible behavior changes without agreed acceptance criteria;
- authentication, signing, secrets, or third-party supply-chain changes;
- cross-repository breaking changes;
- final PR approval or merge.

## GitHub workflow

- Work from scoped, queued issues; respect `hold`, `do-not-merge`, and existing
  ownership.
- If an issue says `report: attached`, read the donated report before asking for
  more logs. Hardware verification is not interchangeable with CI.
- Follow `docs/workflow.md` and `docs/pr-checklist.md` when preparing or
  reviewing a PR.
- Commits use `<type>(<scope>): <description>` and the repo-local
  `Assisted-by:` trailer, never `Co-authored-by:`.

## Working alongside Hive

This repository is worked by Hive, an automated agent fleet that claims
issues labelled `stage/010-actionable` + `approved-direction`. If you are
an agent that is not Hive, feed and unblock that pipeline rather than
running a parallel one. Canonical guidance:
<https://github.com/tuna-os/.github/blob/main/AGENTS.md#working-alongside-hive>

- Don't implement or open a PR covering a `stage/010-actionable` +
  `approved-direction` issue unless James explicitly directs you to;
  skip anything with a live `hive:claim`, `stage/020-claimed`, or
  `stage/030-pr-in-progress`.
- Shape Hive-ready issues (problem, evidence, scope, acceptance
  checklist) instead of writing parallel PRs, and never add
  `approved-direction` to your own filings — that is a human signal.
- An open PR covering an issue locks Hive out of it
  (`stage/040-covered-by-pr`), even if red or abandoned: land promptly
  or close it and release the issue. Resolve review threads promptly.
- Be CI-light: never re-run a full suite to check greenness (cancelled
  ≠ failed), don't push no-op branch updates, batch related changes.
- Label honestly (`epic` is never-claim; `stage/045-needs-decision`
  parks for a maintainer ruling) and don't strip Hive's `stage/*`,
  `agent/*`, or `hive/*` labels.
- Security-sensitive work (auth, crypto, canonicalisation,
  account-recovery, sec-check findings) stays human-gated: shape the
  issue, flag the risk, and stop.
