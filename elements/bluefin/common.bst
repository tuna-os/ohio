kind: manual

sources:
- kind: git_repo
  url: github:projectbluefin/common.git
  # Common publishes weekly YY.MM.N release tags; track releases, not main.
  track: '[0-9][0-9].[0-9][0-9].[0-9]*'
  ref: 26.12.2-0-g32e481a51e8e3fcc777abd7a48f42e053104aaa4
# 0002-ghostty-dual-theme is gone: common's Ghostty profile follows the
# GNOME Dark/Light style itself now.
# 0003-uwelcome-interactive-only is gone: common guards uwelcome on an
# interactive terminal itself now.
- kind: patch
  path: patches/common/0004-policy-drop-redhat-gpg-entries.patch
# 0006-fastfetch-drop-weekly-stats is gone: common prints the weekly
# stats lines only when their count files exist, and Ohio ships none.
# Ohio's own update signatures: a sigstoreSigned scope for
# ghcr.io/tuna-os/ohio that reads files/tuna/signing (installed below).
- kind: patch
  path: patches/common/0007-policy-tuna-os-ohio-sigstore.patch
# Bazaar handles Flatpak bundles, AppStream components and the appstream:,
# flatpak: and flatpak+https: schemes: Ohio has no GNOME Software.
- kind: patch
  path: patches/common/0008-mimeapps-bazaar-handles-flatpak-and-appstream.patch
# A Bazaar hook that offers Tuna's Extensions app in place of GNOME Shell
# extension managers (its script is tuna/bazaar.bst's tuna-hooks.sh).
- kind: patch
  path: patches/common/0009-bazaar-tuna-extensions-hook.patch
# Ohio's curated row (tuna/bazaar.bst) ahead of Bluefin's page.
- kind: patch
  path: patches/common/0010-bazaar-tuna-curated-row-first.patch
# ChairLift: hide the GNOME Shell extension switches (no gnome-extensions on
# Tuna, #172) and send Help to TunaOS and Ohio's issue form (#163).
- kind: patch
  path: patches/common/0011-chairlift-tuna-config.patch
# Report a Problem has no Ohio route in bluefin-report: the launcher opens
# Ohio's issue form instead (#163).
- kind: patch
  path: patches/common/0012-report-ohio-issue-form.patch
# uwelcome: point issues and docs links at Ohio's issue form and tunaos.org/docs (#462).
- kind: patch
  path: patches/common/0013-uwelcome-ohio-links.patch
# Keybindings: drop the Ctrl+Alt+BackSpace and Super+Shift+Return shortcuts
# pointing at the uninstalled goose-desktop (#462).
- kind: patch
  path: patches/common/0014-keybindings-drop-goose-desktop.patch
# Launchers: ChairLift and the help-link handler say Ohio, not Bluefin (#598).
- kind: patch
  path: patches/common/0015-desktop-entries-ohio.patch
# Logo menu: Documentation opens tunaos.org/docs, and no Ask Bluefin (#605).
- kind: patch
  path: patches/common/0015-logo-menu-tunaos-docs.patch
# zsh: append Homebrew to PATH, behind the system tools, as brew.sh does (#588).
- kind: patch
  path: patches/common/0016-zshrc-append-brew-path.patch
# toggle-tpm2: with Secure Boot off, ask again before enrolling without a PIN
# (tuna-os/ohio#590).
- kind: patch
  path: patches/common/0017-toggle-tpm2-secure-boot-off.patch
- kind: git_module
  url: github:projectbluefin/branding/
  path: bluefin-branding
  ref: f5213ca61615bb79a8315fc4c5378a80ca93922e
# Ohio's TunaOS branding replaces Bluefin's logos (files/tuna/branding/README.md).
- kind: local
  path: files/tuna/branding
  directory: ohio-branding
# Ohio's cosign public key and registries.d entry for the policy scope that
# 0007-policy-tuna-os-ohio-sigstore.patch adds.
- kind: local
  path: files/tuna/signing
  directory: ohio-signing
# Ohio's stable and testing streams, for Control Center's stream switch.
- kind: local
  path: files/tuna/chairlift
  directory: ohio-chairlift
# The image's os-release (rendered from tunaos.toml), for the OS name in
# Bazaar's hook dialogs.
- kind: local
  path: files/branding/generated/os-release
  directory: ohio-os-release
- kind: remote
  url: github-raw:projectbluefin/artwork/de74de65647f9109594345fd30966136d70fa458/assets/vector/logos/bluefin/bluefin-logo-light.svg
  ref: d336d743082bded58c561c2c53baf1896dae87d7346224d9d06512e6c247cf74
  filename: bluefin-logo-light.svg
- kind: remote
  url: github-raw:projectbluefin/artwork/de74de65647f9109594345fd30966136d70fa458/assets/vector/logos/bluefin/bluefin-logo-dark.svg
  ref: 4ae1d486e6e73743fad1e1ef625615c4a28e72bbcc0a966ba3c5294303e4e380
  filename: bluefin-logo-dark.svg

build-depends:
- core/sandbox-tools.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/just.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/sed.bst
# common's /etc/containers/policy.json replaces the permissive stock policy
# from containers-common. A compose keeps whichever element stages last, so
# depend on containers-common to stage it first and let common's policy win.
- freedesktop-sdk.bst:components/containers-common.bst

public:
  bst:
    overlap-whitelist:
    - /etc/environment
    - /etc/containers/policy.json
    - /usr/share/pixmaps/gnome-boot-logo.png

variables:
  # Set for -o gaming true, which adds Control Center tasks below.
  chairlift-gaming: 'false'
  strip-binaries: ""

(?):
- gaming == true:
    variables:
      chairlift-gaming: 'true'

config:
  install-commands:
    #   - install -Dm644 -t "%{install-root}%{sysconfdir}/" etc/*
    #   - install -Dm644 -t "%{install-root}%{sysconfdir}/" etc/*
  - |
    # The /var/home/linuxbrew spelling breaks Homebrew's bottle-prefix
    # detection on Dakota's real /home; common respelled everything to
    # /home/linuxbrew in projectbluefin/common#997. Guard against the bad
    # spelling regressing upstream (.agents/skills/dakota-workstation/references/host-homebrew.md).
    # The sandbox has bash, coreutils and sed but no grep or find
    # (core/sandbox-tools.bst), so walk the tree with globstar and print
    # matching files with sed's F command.
    linuxbrew_refs="$(bash -O globstar -O dotglob -O nullglob -c '
      for f in system_files/shared/** system_files/bluefin/**; do
        if [ -f "$f" ] && [ ! -L "$f" ]; then
          sed -n "\#/var/home/linuxbrew#{F;q}" "$f"
        fi
      done')"
    if [ -n "$linuxbrew_refs" ]; then
      printf '%s\n' "$linuxbrew_refs" >&2
      echo "ERROR: /var/home/linuxbrew references above break brew bottle-prefix detection — fix them in projectbluefin/common" >&2
      exit 1
    fi

    cp -r system_files/bluefin/usr/./ "%{install-root}%{prefix}/"
    cp -r system_files/shared/usr/./ "%{install-root}%{prefix}/"
    cp -r system_files/bluefin/etc/./ "%{install-root}%{sysconfdir}/"
    cp -r system_files/shared/etc/./ "%{install-root}%{sysconfdir}/"
    cp -r bluefin-branding/system_files/etc/./ "%{install-root}%{sysconfdir}/"

    # common lets wheel run `bootc upgrade` without a password, and sudoers
    # accepts any arguments there, including `--apply`, which reboots (#592).
    # Ohio updates as root from tuna-update.service, so it needs no rule.
    # Upstream: system_files/shared/etc/sudoers.d/001-bootc in
    # https://github.com/projectbluefin/common. Drop this once common stops
    # shipping it. scripts/check_sudoers.py checks the composed image.
    rm -f "%{install-root}%{sysconfdir}/sudoers.d/001-bootc"

    # Automatic updates are tuna/updates.bst's timers, not uupd. Drop common's
    # uupd units and their triggers. Fail if upstream renames them, so uupd
    # cannot come back unseen.
    UNITS="%{install-root}%{prefix}/lib/systemd/system"
    if [ ! -f "$UNITS/uupd.timer" ]; then
      echo "ERROR: common's uupd timer changed upstream; re-fit the replacement" >&2
      exit 1
    fi
    rm -rf "$UNITS"/uupd*.service "$UNITS"/uupd*.timer "$UNITS"/uupd.service.d \
      "%{install-root}%{prefix}/lib/systemd/system-preset/01-uupd.preset" \
      "%{install-root}%{prefix}/lib/udev/rules.d/99-uupd-on-ac.rules" \
      "%{install-root}%{datadir}/polkit-1/rules.d/uupd.rules"

    # Ohio is dropping ujust for its settings apps. These two common files hold
    # only `update` and `report`, which Control Center and the Report a Problem
    # launcher already do. `rm` without -f fails if upstream renames either.
    rm "%{install-root}%{datadir}/ublue-os/just/update.just" \
      "%{install-root}%{datadir}/ublue-os/just/60-report.just"

    # GNOME's Extension Manager installs GNOME Shell extensions, which Tuna
    # Desktop cannot run; Tuna's own Extensions app replaces it. Drop
    # common's preinstall and its Brewfile entry, and fail if upstream
    # renames either so the removal can't silently stop working.
    EM_PRE="%{install-root}%{datadir}/flatpak/preinstall.d/com.mattjakeman.ExtensionManager.preinstall"
    EM_BREW="%{install-root}%{datadir}/ublue-os/homebrew/system-flatpaks.Brewfile"
    if [ ! -f "$EM_PRE" ] || [ "$(sed -n '/"com\.mattjakeman\.ExtensionManager"/p' "$EM_BREW" | wc -l)" != 1 ]; then
      echo "ERROR: common's Extension Manager preinstall or Brewfile entry changed upstream; re-fit the removal" >&2
      exit 1
    fi
    rm -f "$EM_PRE"
    sed -i '/"com\.mattjakeman\.ExtensionManager"/d' "$EM_BREW"
    # The logo menu's "Extensions" entry and the Utilities folder open Tuna's
    # Extensions app (org.tuna.Extensions, `tuna-extensions`) instead.
    EM_MENU="%{install-root}%{sysconfdir}/dconf/db/distro.d/04-bluefin-custom-command-menu"
    EM_FOLDERS="%{install-root}%{sysconfdir}/dconf/db/distro.d/01-bluefin-folders"
    if [ "$(sed -n '\#/usr/bin/flatpak run com\.mattjakeman\.ExtensionManager#p' "$EM_MENU" | wc -l)" != 1 ] ||
       [ "$(sed -n "/'com\.mattjakeman\.ExtensionManager\.desktop'/p" "$EM_FOLDERS" | wc -l)" != 1 ]; then
      echo "ERROR: common's Extension Manager menu or folder entry changed upstream; re-fit the replacement" >&2
      exit 1
    fi
    sed -i 's#/usr/bin/flatpak run com\.mattjakeman\.ExtensionManager#/usr/bin/tuna-extensions#' "$EM_MENU"
    sed -i "s#'com\.mattjakeman\.ExtensionManager\.desktop'#'org.tuna.Extensions.desktop'#" "$EM_FOLDERS"

    # Bazaar's hook dialogs name the OS: common's say "on Bluefin" and
    # Ohio's own (0009) "@OS_NAME@". Both take NAME from the os-release the
    # image ships (files/branding/generated/os-release), so a rename in
    # tunaos.toml follows. Fail if upstream drops the phrase or any
    # "Bluefin" survives, so the rebrand cannot silently stop.
    OS_NAME="$(. ohio-os-release/os-release && printf '%s' "${NAME}")"
    BAZAAR_YAML="%{install-root}%{sysconfdir}/bazaar/bazaar.yaml"
    if [ -z "${OS_NAME}" ] || [ "$(sed -n '/ on Bluefin /p' "${BAZAAR_YAML}" | wc -l)" -lt 1 ]; then
      echo "ERROR: common's Bazaar hook text changed upstream or os-release has no NAME; re-fit the rebrand" >&2
      exit 1
    fi
    sed -i -e "s/ on Bluefin / on ${OS_NAME} /g" -e "s/On Bluefin, /On ${OS_NAME}, /g" \
      -e "s/ Bluefin installs / ${OS_NAME} installs /g" \
      -e "s/@OS_NAME@/${OS_NAME}/g" "${BAZAAR_YAML}"
    if [ "$(sed -n '/Bluefin\|@OS_NAME@/p' "${BAZAAR_YAML}" | wc -l)" != 0 ]; then
      sed -n '/Bluefin\|@OS_NAME@/p' "${BAZAAR_YAML}" >&2
      echo "ERROR: Bazaar hook text above still names Bluefin; extend the rebrand" >&2
      exit 1
    fi

    # Mirror the image's canonical Bazaar files under /usr/share/ohio/bazaar
    # so ohio-bazaar-migrate (tuna/bazaar.bst) can reconcile inherited
    # /etc/bazaar files after a bootc switch or upgrade.
    install -d "%{install-root}%{datadir}/ohio/bazaar"
    cp -a "%{install-root}%{sysconfdir}/bazaar/." "%{install-root}%{datadir}/ohio/bazaar/"

    # policy.json requires ghcr.io/tuna-os/ohio to be signed by this key
    # (0007-policy-tuna-os-ohio-sigstore.patch). A wrong or missing key stops
    # updates on every machine, so refuse to build without a real PEM key.
    if [ "$(sed -n '1p' ohio-signing/tuna-os.pub)" != "-----BEGIN PUBLIC KEY-----" ]; then
      echo "ERROR: files/tuna/signing/tuna-os.pub is not a cosign public key; the owner must supply Ohio's cosign.pub" >&2
      exit 1
    fi
    install -Dm644 ohio-signing/tuna-os.pub "%{install-root}%{prefix}/lib/pki/containers/tuna-os.pub"
    install -Dm644 ohio-signing/tuna-os.yaml "%{install-root}%{sysconfdir}/containers/registries.d/tuna-os.yaml"

    install -Dm644 ohio-chairlift/channels.yml "%{install-root}%{datadir}/chairlift/channels.yml"

    # Gaming images only: Control Center offers password-free session switching
    # as two tasks on its Maintenance page (gaming/session-integration.bst has
    # the scripts). Listing actions also replaces ChairLift's default one.
    if [ "%{chairlift-gaming}" = true ]; then
      config="%{install-root}%{datadir}/chairlift/config.yml"
      # Below the group, which is itself indented.
      sed 's/^/    /' ohio-chairlift/session-switch-actions.yml > session-switch-actions.indented
      sed -i '/^  maintenance_cleanup_group:$/{
        n
        s/^    enabled: false$/    enabled: true/
        r session-switch-actions.indented
      }' "${config}"
      if ! grep -A1 '^  maintenance_cleanup_group:$' "${config}" | grep -qx '    enabled: true' ||
        ! grep -q ohio-session-switch-allow "${config}"; then
        echo "ERROR: common's ChairLift maintenance_cleanup_group changed upstream; re-fit the gaming tasks" >&2
        exit 1
      fi
    fi

    # common ships Firefox defaults in /usr/share/ublue-os/firefox-config, but
    # Flatpak Firefox only reads system prefs from its systemconfig extension
    # point, mounted at /app/etc/firefox. Lay the prefs out as that extension
    # and link the unmanaged extension path at it, so the sandbox always sees
    # the prefs of the booted image. Without this none of common's Firefox
    # prefs apply, including the one that turns on xdg-native-messaging-proxy.
    FIREFOX_SYSTEMCONFIG="%{datadir}/ublue-os/firefox-systemconfig"
    if ! ls system_files/bluefin/usr/share/ublue-os/firefox-config/*.js >/dev/null 2>&1; then
      echo "ERROR: common no longer ships firefox-config/*.js: re-fit the Firefox systemconfig extension" >&2
      exit 1
    fi
    install -Dm644 -t "%{install-root}${FIREFOX_SYSTEMCONFIG}/defaults/pref" \
      system_files/bluefin/usr/share/ublue-os/firefox-config/*.js
    install -Dm644 /dev/null "%{install-root}${FIREFOX_SYSTEMCONFIG}/defaults/pref/99-ohio.js"
    cat > "%{install-root}${FIREFOX_SYSTEMCONFIG}/defaults/pref/99-ohio.js" <<'EOF'
    // Allow local OAuth callback pages (such as GNOME Online Accounts Matrix
    // sign-in) to close their own browser tab after completing sign-in.
    pref("dom.allow_scripts_to_close_windows", true);
    EOF
    install -Dm644 /dev/null "%{install-root}${FIREFOX_SYSTEMCONFIG}/policies/policies.json"
    cat > "%{install-root}${FIREFOX_SYSTEMCONFIG}/policies/policies.json" <<'EOF'
    {
      "policies": {
        "OfferToSaveLoginsDefault": false
      }
    }
    EOF
    install -Dm644 /dev/null "%{install-root}%{prefix}/lib/tmpfiles.d/firefox-flatpak-systemconfig.conf"
    printf 'L+ /var/lib/flatpak/extension/org.mozilla.firefox.systemconfig/%{arch}/stable - - - - %s\n' \
      "${FIREFOX_SYSTEMCONFIG}" > "%{install-root}%{prefix}/lib/tmpfiles.d/firefox-flatpak-systemconfig.conf"

    # Default Bluefin shell MOTD to disabled, while allowing user overrides.
    install -Dm644 /dev/null "%{install-root}%{sysconfdir}/profile.d/bluefin-shell-defaults.sh"
    cat > "%{install-root}%{sysconfdir}/profile.d/bluefin-shell-defaults.sh" <<'EOF'
    : "${BLUEFIN_SHELL_ENABLE_MOTD:=0}"
    export BLUEFIN_SHELL_ENABLE_MOTD
    EOF

    # Generate ujust completions to match the upstream common image.
    install -d \
      "%{install-root}%{datadir}/bash-completion/completions" \
      "%{install-root}%{datadir}/zsh/site-functions" \
      "%{install-root}%{datadir}/fish/vendor_completions.d"
    just --completions bash | sed -E 's/([\(_" ])just/\1ujust/g' > "%{install-root}%{datadir}/bash-completion/completions/ujust"
    just --completions zsh | sed -E 's/([\(_" ])just/\1ujust/g' > "%{install-root}%{datadir}/zsh/site-functions/_ujust"
    just --completions fish | sed -E 's/([\(_" ])just/\1ujust/g' > "%{install-root}%{datadir}/fish/vendor_completions.d/ujust.fish"

    # Map Bluefin icons to GNOME OS expected names
    # About dialog (gnome-control-center reads LOGO=img-logo-icon from os-release,
    # then looks for img-logo-icon-text-dark, img-logo-icon-text, img-logo-icon-dark, img-logo-icon)
    # Ohio's TunaOS lettermark: "-dark" names are for the dark style, so they
    # get the light-text lettermark.
    install -Dm644 ohio-branding/ohio-lettermark-dark.svg "%{install-root}%{datadir}/pixmaps/img-logo-icon-text.svg"
    install -Dm644 ohio-branding/ohio-lettermark.svg "%{install-root}%{datadir}/pixmaps/img-logo-icon-text-dark.svg"
    install -Dm644 ohio-branding/ohio.svg "%{install-root}%{datadir}/pixmaps/img-logo-icon.svg"
    install -Dm644 ohio-branding/ohio.svg "%{install-root}%{datadir}/pixmaps/img-logo-icon-dark.svg"
    # ohio-lettermark.svg at the greeter's 150 px width (Bluefin's footprint).
    install -Dm644 ohio-branding/ohio-gdm-wordmark.svg "%{install-root}%{datadir}/pixmaps/ohio-gdm-wordmark.svg"
    # GNOME OS boot logo
    install -Dm644 ohio-branding/ohio-boot-logo.png "%{install-root}%{datadir}/pixmaps/gnome-boot-logo.png"

    # Create dconf profile so the distro system database is read
    mkdir -p "%{install-root}%{sysconfdir}/dconf/profile"
    printf 'user-db:user\nsystem-db:distro\n' > "%{install-root}%{sysconfdir}/dconf/profile/user"

    # Match Bluefin/Fedora's login-screen schema default; GDM positions it bottom-center.
    printf "[org.gnome.login-screen]\nlogo='%{datadir}/pixmaps/ohio-gdm-wordmark.svg'\n" > "%{install-root}%{datadir}/glib-2.0/schemas/zz1-bluefin-gdm.gschema.override"

    # Ohio's fastfetch is TunaOS's (tuna/branding.bst): plain fastfetch reads
    # /etc/xdg/fastfetch after the user's own config. common's aliases run
    # Bluefin's config and logos with --config, which hides both, so drop
    # them, their wrapper and Bluefin's fastfetch configs.
    rm -f "%{install-root}%{sysconfdir}/profile.d/ublue-fastfetch.sh" \
      "%{install-root}%{datadir}/fish/vendor_conf.d/ublue-fastfetch.fish" \
      "%{install-root}%{bindir}/ublue-fastfetch" \
      "%{install-root}%{bindir}/ublue-bling-fastfetch" \
      "%{install-root}%{sysconfdir}/ublue-os/fastfetch.json" \
      "%{install-root}%{datadir}/ublue-os/fastfetch.jsonc"
    # Ohio has one terminal, Blueshell; tuna/branding.bst lists it for the
    # GNOME desktop name in place of common's Ptyxis and Ghostty.
    rm -f "%{install-root}%{datadir}/xdg-terminal-exec/gnome-xdg-terminals.list"

    # Dakota uses its own ublue-motd (from motd.bst) with a double-display guard.
    # Remove common's umotd.sh hook to prevent dual MOTD on every login.
    rm -f "%{install-root}%{sysconfdir}/profile.d/umotd.sh"

    # System Update, Community and Documentation launchers duplicate Control Center,
    # which already provides updates, the Community discussions link and the Bluefin
    # PDF docs on Dakota. Drop the three icons common ships for Bluefin/bluefin-lts.
    rm -f "%{install-root}%{datadir}/applications/system-update.desktop"
    rm -f "%{install-root}%{datadir}/applications/discourse.desktop"
    rm -f "%{install-root}%{datadir}/applications/documentation.desktop"

    # Add BudsLink to default system flatpaks
    echo 'flatpak "io.github.maniacx.BudsLink"' >> "%{install-root}%{datadir}/ublue-os/homebrew/system-flatpaks.Brewfile"

    # Mirror the image's canonical /etc/xdg/mimeapps.list under
    # /usr/share/ohio/xdg/mimeapps.list so ohio-mimeapps-migrate
    # (tuna/mimeapps-migrate.bst) can reconcile retained stock MIME defaults
    # after an in-place bootc switch or upgrade.
    install -Dm0644 "%{install-root}%{sysconfdir}/xdg/mimeapps.list" \
      "%{install-root}%{datadir}/ohio/xdg/mimeapps.list"
  - "%{install-extra}"
