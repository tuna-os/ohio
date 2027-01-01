# Patch management

Patches apply in **alphabetical filename order**. Numbers in filenames control application order.

## Lifecycle

```text
Add patch → Upstream-Status header → track upstream PR →
upstream merges → junction bump includes fix → drop patch
```

Every patch is maintenance debt. The goal is an empty queue: send the fix to
the project that owns the bug, and drop the patch as soon as it's upstream. The
standing order in [AGENTS.md](../AGENTS.md#standing-order-fix-it-upstream) covers
workarounds that are not patches too.

## Junction bumps

When bumping a junction: verify every patch in the relevant `patches/` directory still applies; update or drop any that target a `ref:` no longer in the new junction. Kernel patches (`patches/linux/`) apply against kernel source — verify against the new kernel version too.

## GTK session restore patches (two copies)

`patches/gtk/0002` onwards are Ohio's copy of tuna-desktop's
`patches/gtk-session-restore`. tuna-desktop's is the original: change a patch
there first, then copy it here as the next number up (`0001` is Ohio's own)
and keep the `Upstream-Status:` paragraph. Nothing else may differ.
`scripts/check-gtk-session-restore.sh` enforces this when
`tuna/tuna-desktop.bst` builds, so a tuna-desktop bump that changes them fails
until Ohio's copy is updated in the same change.

## Required header

Every patch must have an `Upstream-Status:` header:

| Value | Meaning |
|---|---|
| `Submitted` | PR or MR opened upstream |
| `Accepted` | Upstream merged, waiting for junction bump |
| `Pending` | Not yet submitted |
| `Not-applicable` | Dakota-specific, will never go upstream |

Include upstream commit or PR link when backporting.

## Exit conditions

Document the exit condition in the patch header:

```text
# Exit: Drop when fdsdk bumps to X.Y
# Exit: Drop after GBM gnome-51 reaches commit abc123
```

Ohio's current patch queue, inherited from Dakota, still carries a small set of downstream-only fixes for FSDK and GNOME Build Meta. Keep the headers updated as each patch is reviewed so it stays obvious whether the behavior is still pending upstream or has become part of the stock junction.
