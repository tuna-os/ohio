# Ohio branding

Generated with tuna-os/tunaOS `scripts/branding/make-logos.py` and
`make-lettermarks.py` (tunaOS 9952d0d): Ohio's mark is the Noto Emoji fish
U+1F41F (Apache License 2.0), and its name is set in Baloo 2 ExtraBold (SIL
Open Font License 1.1, `OFL-Baloo2.txt`) with the TunaOS accent `#0069DA`.

- `ohio.svg` — the mark (About dialog icon).
- `ohio-lettermark.svg` — light text, for dark screens (GDM, About in dark style).
- `ohio-lettermark-dark.svg` — dark text, for light screens.
- `ohio-gdm-wordmark.svg` — `ohio-lettermark.svg` sized 150x53 for the greeter.
- `ohio-boot-logo.png` — `ohio-lettermark.svg` at 48 px high (gnome-boot-logo).

The same PNG is `files/plymouth/ohio-boot-logo.png`, the Plymouth watermark.
Regenerate all of them together; builds never run the generators.

Ohio's other TunaOS assets, installed by `elements/tuna/branding.bst`
(docs/branding.md):

- `ohio-fastfetch.txt` — Ohio's name as fastfetch's two-tone lettermark,
  made with tunaOS `scripts/branding/make-fastfetch-logos.py`'s renderer
  (pyfiglet 1.0.4, ANSI Shadow; it reproduces tunaOS's `albacore.txt`
  byte for byte). `$1` is the accent, `$2` the grey shading.
- `fastfetch.jsonc` — TunaOS's fastfetch layout for Ohio;
  `tunaos-fastfetch.sh` and `.fish` point `neofetch` at plain fastfetch.
- `zz2-ohio-branding.gschema.override` — wallpaper, accent, Run a Command's
  terminal and the dock.
- `tunaos-wallpapers.xml` — the wallpaper in Settings' Appearance page. The
  image itself is fetched from tunaOS, pinned by checksum.
- `xdg-terminals.list` — Blueshell first for xdg-terminal-exec.
