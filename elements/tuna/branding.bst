# Ohio's TunaOS branding beyond the marks common.bst installs: the wallpaper,
# fastfetch, the accent, the default terminal and the identity file TunaOS's
# desktop scripts read. docs/branding.md lists each surface and its check.
#
# The wallpaper is TunaOS's own art: albacore's anime painting, which TunaOS
# uses for every image with the generic fish mark and blue accent that Ohio
# has (tuna-os/tunaOS docs/branding/anime-wallpapers.md records its source
# and checksum; the repository is Apache-2.0). It is pinned to a tunaOS
# commit and that checksum; a new wallpaper is a branding decision.
kind: manual

sources:
- kind: local
  path: files/tuna/branding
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
    # fastfetch: Ohio's lettermark in its accent, read from /etc/xdg after
    # the user's own config. neofetch runs fastfetch.
    install -Dm644 ohio-fastfetch.txt "%{install-root}%{datadir}/tunaos/fastfetch/ohio.txt"
    install -Dm644 fastfetch.jsonc "%{install-root}%{sysconfdir}/xdg/fastfetch/config.jsonc"
    install -Dm644 tunaos-fastfetch.sh "%{install-root}%{sysconfdir}/profile.d/tunaos-fastfetch.sh"
    install -Dm644 tunaos-fastfetch.fish \
      "%{install-root}%{datadir}/fish/vendor_conf.d/tunaos-fastfetch.fish"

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
    # LOGO-text-dark, LOGO-text, LOGO-dark, then LOGO).
    pixmaps="%{install-root}%{datadir}/pixmaps"
    install -Dm644 ohio.svg "$pixmaps/tunaos.svg"
    install -Dm644 ohio.svg "$pixmaps/tunaos-dark.svg"
    install -Dm644 ohio-lettermark-dark.svg "$pixmaps/tunaos-text.svg"
    install -Dm644 ohio-lettermark.svg "$pixmaps/tunaos-text-dark.svg"

  - |
    # The identity TunaOS's desktop scripts and checks read
    # (tuna-os/tunaOS build_scripts/90-image-info.sh).
    install -d "%{install-root}%{datadir}/tunaos"
    cat > "%{install-root}%{datadir}/tunaos/identity.env" <<'EOF_IDENTITY'
    TUNAOS_VARIANT='ohio'
    TUNAOS_ACCENT='#0069DA'
    TUNAOS_ACCENT_RGB='0,105,218'
    TUNAOS_GNOME_ACCENT='blue'
    TUNAOS_BASE='GNOME OS'
    TUNAOS_HOMAGE='the blue of the TunaOS fish'
    TUNAOS_PROJECT_NAME='TunaOS'
    EOF_IDENTITY
