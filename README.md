# Ohio

[Bluefin Dakota](https://github.com/projectbluefin/dakota), built entirely from source on [GNOME OS](https://os.gnome.org/), with [Tuna Desktop](https://github.com/tuna-os/tuna-desktop) in place of GNOME Shell.

Ohio is a fork of `projectbluefin/dakota` and merges its upstream regularly so it stays at parity with Dakota. Ohio's own changes are:

- **Tuna Desktop replaces GNOME Shell and Mutter.** `elements/tuna/meta-gnome-core-shell.bst` overrides gnome-build-meta's GNOME core without them. `elements/tuna/tuna-desktop.bst` builds Tuna Desktop from its `main` branch, and track-bst-sources bumps it.
- **The login screen is Tuna's own greeter on GDM's daemon.** It is GDM's `gnome-login` session with `tuna-greeter` in place of GNOME Shell (`elements/tuna/greeter.bst`). Tuna is GDM's `FallbackSession`, and the GNOME Shell sessions are removed.
- **No GNOME Shell extensions.** There is no shell to run them in.

### Known gaps

- **First-boot account creation on fresh installs waits on tuna-desktop#1431.** GNOME Initial Setup normally runs in a GNOME Shell session. Tuna Desktop's restricted `--initial-setup` mode replaces it, and `elements/tuna/greeter.bst` enables it as soon as the tracked tuna-desktop ships it. Switching an existing install (`bootc switch`) keeps its accounts and is not affected.
- Tuna Desktop's own status is in its [v1 checklist](https://github.com/tuna-os/tuna-desktop/blob/main/docs/v1.md).

## Built-in feedback loop

Dakota doesn't eat tickets; it treats them as evidence. Every user running Dakota is part of a structured loop that feeds directly back into the issue tracker. When something breaks on your hardware, you have three commands:

| Command | What it does |
|---|---|
| `ujust report` | Captures your system state, shows you the report, and files the issue for you. One command instead of a wall of "please attach logs." |
| `ujust confirm <issue>` | Tells the team your hardware hits the same bug. Adds a hardware fingerprint to the issue — no duplicate filing. |
| `ujust verify <issue>` | After a fix ships in a nightly, confirms it works on your machine. Closes the loop with evidence. |

No telemetry. No phone-home. You review every report before it leaves your machine. The app publishes it with your own GitHub login and attaches it to the issue; a secret gist is used only as a fallback.

## Image streams

|        Tag |  Stream |                                                                                                    What it is |
| ---------: | ------: | ------------------------------------------------------------------------------------------------------------: |
|  `:stable` |  Stable |                                                     GNOME 51 — production. Weekly promotions from `:testing`. |
| `:testing` |     Dev |                                              GNOME 51 — daily builds from the `testing` branch. Boot-check gated. |
|    `:next` | Rolling |                                       Tracks gnome-build-meta `master` daily (currently disabled).            |

## ISO Download

[dakota-live-latest.iso](https://projectbluefin.dev/dakota-live-latest.iso) · [Checksum](https://projectbluefin.dev/dakota-live-latest.iso-CHECKSUM)

## Secure Boot

- Run: `ujust enroll-secure-boot-key`
- Check EAC readiness: `ujust check-anticheat`

## Known gaps

See the [open issues](https://github.com/projectbluefin/dakota/issues) for where things stand.

## Contributing or building from source

See [AGENTS.md](AGENTS.md) for the full contributor workflow, build instructions, and PR checklist.

![Dakotaraptor](https://github.com/user-attachments/assets/ee92291d-a617-496e-abb6-9045a4c665ce)
