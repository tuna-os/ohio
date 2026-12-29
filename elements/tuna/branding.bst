# Ohio's TunaOS branding beyond the marks common.bst installs. Everything that
# tunaos.toml decides (fastfetch, /etc/issue, the accent, identity.env, the
# project logo and the runtime branding check) is rendered by
# scripts/render-branding.sh into files/branding/generated/rootfs/ and copied
# first; then Ohio's drawn marks, the wallpaper and the default terminal.
# docs/branding.md lists each surface and its check.
#
# The wallpaper is TunaOS's own art: albacore's anime painting, TunaOS's
# default, because Ohio has none of its own (tuna-os/tunaOS
# docs/branding/anime-wallpapers.md records its source and checksum; the
# repository is Apache-2.0). It is pinned to a tunaOS commit and that
# checksum; a new wallpaper is a branding decision.
kind: manual

sources:
- kind: local
  path: files/tuna/branding
- kind: local
  path: files/branding/generated/rootfs
  directory: generated
- kind: remote
  url: github-raw:tuna-os/tunaOS/cf4605166b0df249ed748cfdf3133d15e4994855/system_files/usr/share/backgrounds/tunaos/albacore.jpg
  ref: 01f96d5dfba7c2570937eadc71de12388ca11ddf927031786fdbfb0d7b48ea2c
  filename: albacore.jpg

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    # TunaOS's layout: the image's own name, and tunaos-default.jpg, the
    # path every default names (tuna-os/tunaOS docs/BRANDING.md, Wallpapers).
    install -Dm644 albacore.jpg "%{install-root}%{datadir}/backgrounds/tunaos/ohio.jpg"
    install -Dm644 albacore.jpg "%{install-root}%{datadir}/backgrounds/tunaos/tunaos-default.jpg"
    install -Dm644 tunaos-wallpapers.xml \
      "%{install-root}%{datadir}/gnome-background-properties/tunaos-wallpapers.xml"
    # Wallpaper, accent, Run a Command's terminal and the dock.
    install -Dm644 zz2-ohio-branding.gschema.override \
      "%{install-root}%{datadir}/glib-2.0/schemas/zz2-ohio-branding.gschema.override"

  - |
    # Ohio ships no monthly Bluefin wallpaper XML and no gnome-keyring-daemon
    # (oo7 provides the Secret Service). Migrated accounts keep the inherited
    # Bluefin wallpaper timer enabled, and migrated /etc keeps the keyring
    # launchers, so each login logged a failed unit and generator errors.
    # Mask the units and hide the launchers. A user-edited /etc copy of a
    # launcher survives the ostree /etc merge, and a custom wallpaper is
    # never touched.
    install -d "%{install-root}%{sysconfdir}/systemd/user"
    for unit in bluefin-dynamic-wallpaper.timer bluefin-dynamic-wallpaper.service; do
      ln -sf /dev/null "%{install-root}%{sysconfdir}/systemd/user/$unit"
    done
    for launcher in gnome-keyring-secrets gnome-keyring-pkcs11; do
      install -Dm644 "$launcher.desktop" \
        "%{install-root}%{sysconfdir}/xdg/autostart/$launcher.desktop"
    done

  - |
    # tunaos.toml's: fastfetch and its art, /etc/issue, the GNOME
    # accent, identity.env, the project logo under os-release LOGO and the
    # runtime check with its boot unit. The splash selection
    # (plymouthd.defaults) goes into the junction's theme element instead
    # (bluefin/plymouth-bluefin-theme.bst), so the initramfs carries it.
    rm generated/usr/share/plymouth/plymouthd.defaults
    cp -a generated/. "%{install-root}/"

  - |
    # Blueshell first for the Tuna session's desktop names
    # (XDG_CURRENT_DESKTOP=Tuna:GNOME), and in the system config list that
    # xdg-terminal-exec reads before any list in /usr/share, for callers with
    # no desktop names. The upstream list (bluefin/xdg-terminal-exec.bst)
    # stays: it only excludes terminals. A user's ~/.config list still wins.
    for list in tuna-xdg-terminals.list gnome-xdg-terminals.list; do
      install -Dm644 xdg-terminals.list "%{install-root}%{datadir}/xdg-terminal-exec/$list"
    done
    install -Dm644 xdg-terminals.list "%{install-root}%{sysconfdir}/xdg/xdg-terminals.list"

  - |
    # os-release's LOGO is the project id, as on TunaOS; Ohio's mark and
    # lettermarks under that icon name (GNOME Settings' About tries
    # LOGO-text-dark, LOGO-text, LOGO-dark, then LOGO). Initial Setup and the
    # welcome look LOGO up in the icon theme, which wins over pixmaps, so the
    # mark also replaces the rendered TunaOS fish there.
    install -Dm644 ohio.svg "%{install-root}%{datadir}/icons/hicolor/scalable/apps/tunaos.svg"
    pixmaps="%{install-root}%{datadir}/pixmaps"
    install -Dm644 ohio.svg "$pixmaps/tunaos.svg"
    install -Dm644 ohio.svg "$pixmaps/tunaos-dark.svg"
    install -Dm644 ohio-lettermark-dark.svg "$pixmaps/tunaos-text.svg"
    install -Dm644 ohio-lettermark.svg "$pixmaps/tunaos-text-dark.svg"

