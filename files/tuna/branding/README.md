# Ohio branding

Generated with tuna-os/tunaOS `scripts/branding/make-logos.py` and
`make-lettermarks.py`: Ohio's mark is the Noto Emoji ear of corn U+1F33D
(Apache License 2.0), the `emoji` of its record in `tunaos.toml`. Its name is
set in Baloo 2 ExtraBold (SIL Open Font License 1.1, `OFL-Baloo2.txt`) with
the TunaOS accent `#0069DA`.

- `ohio.svg` — the mark (About dialog icon).
- `ohio-lettermark.svg` — light text, for dark screens (GDM, About in dark style).
- `ohio-lettermark-dark.svg` — dark text, for light screens.
- `ohio-gdm-wordmark.svg` — `ohio-lettermark.svg` sized 150x53 for the greeter.
- `ohio-boot-logo.png` — `ohio-lettermark.svg` at 48 px high (gnome-boot-logo).

The same PNG is `files/plymouth/ohio-boot-logo.png`, the watermark of the bgrt
theme for a system that selects it. Ohio's own boot theme is
`files/plymouth/ohio`, drawn by `scripts/make-plymouth-theme.py`
(docs/branding.md).
Regenerate all of them together; builds never run the generators.

Ohio's other TunaOS assets, installed by `elements/tuna/branding.bst`
(docs/branding.md):

- `zz2-ohio-branding.gschema.override` — wallpaper, accent, Run a Command's
  terminal and the dock.
- `tunaos-wallpapers.xml` — the wallpaper in Settings' Appearance page. The
  image itself is fetched from tunaOS, pinned by checksum.
- `xdg-terminals.list` — Blueshell first for xdg-terminal-exec.
