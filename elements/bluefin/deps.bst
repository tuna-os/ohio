# Historical path note: despite the directory name, this is Dakota's package
# manifest. Add or remove image content via `.bst` elements here — never via
# dnf/RPM/Containerfile overlay logic.
kind: stack

depends:
  - gnome-build-meta.bst:gnomeos-deps/deps.bst

  # Ohio: Tuna Desktop and its login screen replace GNOME Shell; GNOME
  # Shell extensions have no shell to run in.
  - tuna/tuna-desktop.bst
  - tuna/greeter.bst
  # Tuna Desktop on Rune: an extra, experimental session to pick at login.
  - tuna/runa.bst
  # Tuna Setup, first login's pages on Rune; GNOME Initial Setup stays the
  # fallback (elements/tuna/tuna-setup.bst).
  - tuna/tuna-setup.bst
  # Spiel speech synthesis: libspiel, the eSpeak NG and Piper speech
  # providers and the default Piper voice (docs/speech.md).
  - tuna/spiel/spiel.bst

  # IBus Rime; users select their own input sources in GNOME.
  - bluefin/ibus-rime.bst

  - bluefin/brew.bst
  - bluefin/brew-tarball.bst
  # GeoClue's agent, LocalSearch and default fonts in Tuna's session.
  - tuna/session-integration.bst
  # Disable seatd.service so libseat uses systemd-logind instead of starting
  # an unused seatd daemon without a seat group.
  - tuna/seatd-preset.bst
  # xprop for at-spi2-core's Xwayland hook, which publishes AT_SPI_BUS (#159).
  - tuna/xprop.bst
  # GNOME Shell's and Mutter's schemas and Settings' shortcut lists, which
  # Tuna Desktop honours without GNOME Shell.
  - tuna/gnome-keybinding-schemas.bst

  - bluefin/tailscale.bst
  # Tuna extension ports of Dakota's GNOME Shell extensions
  # (extensions/README.md), the daemons they drive and Dakota's defaults.
  # The GNOME Shell extension elements stay out: Ohio has no GNOME session.
  - bluefin/tailscale-setup.bst
  - bluefin/syncthing.bst
  - tuna/ohio-extensions.bst
  - tuna/extension-defaults.bst
  - tuna/valent.bst
  - tuna/valent-nautilus.bst
  # uupd's binary, for Gaming Mode's update page; tuna/updates.bst updates.
  - bluefin/uupd.bst
  - tuna/updates.bst
  - bluefin/chairlift.bst


  # Ohio's terminal: Blueshell, in place of Dakota's Ghostty.
  - tuna/blueshell.bst

  - bluefin/fastfetch.bst
  - bluefin/nerd-fonts-symbols.bst
  - bluefin/gum.bst
  - bluefin/tealdeer.bst
  - bluefin/ydotool.bst
  - bluefin/kanata.bst
  - bluefin/umotd.bst
  - bluefin/uwelcome.bst

  - bluefin/common.bst
  - bluefin/bluefin-docs.bst
  - bluefin/user-avatars.bst
  - bluefin/just-overrides.bst
  - bluefin/zswap-config.bst
  - tuna/splash-kargs.bst
  - tuna/unlock-wait-kargs.bst
  - tuna/bluetooth-kargs.bst
  - bluefin/kexec-disable.bst
  - bluefin/swapfile.bst
  # Weekly TRIM: util-linux's fstrim.timer.
  - bluefin/fstrim.bst
  - bluefin/firstboot-date.bst
  - bluefin/firstboot-services.bst
  - bluefin/flatpak-apps.bst
  # The TunaOS office suite as preinstalled Flatpaks from FlatPark, and GNOME
  # Text Editor as the plain-text default.
  - tuna/office-suite.bst
  - tuna/compass.bst
  # The agent features' apps, off until the person picks an agent: Agents
  # (a FlatPark preinstall) and its backend omp.
  - tuna/agents.bst
  - tuna/omp.bst
  # Dictation, on by default: Hex (a FlatPark preinstall) and its dconf default.
  - tuna/dictation.bst
  # Ohio's Bazaar hook and bazaar.service preset, on top of common's Bazaar.
  - tuna/bazaar.bst
  # Opens .flatpakrepo files (Bazaar does not).
  - tuna/flatpakrepo-handler.bst
  - bluefin/bootc-install-config.bst
  # Disable junction units that Dakota does not want enabled.
  - bluefin/systemd-presets.bst
  - bluefin/composefs-loop-udisks-ignore.bst
  - bluefin/udev-groups.bst
  - bluefin/gnome-epub-thumbnailer.bst
  # Papers is preinstalled from Flathub as org.gnome.Papers instead of built
  # from gnome-build-meta.
  # TunaOS wallpaper, fastfetch, accent and default terminal, in place of
  # Bluefin's wallpapers (docs/branding.md).
  - tuna/branding.bst
  # org.gnome.shell's schemas, which Tuna's dock, app grid and shell
  # keybindings read.
  - tuna/gnome-shell-schemas.bst

  - bluefin/uutils-coreutils.bst
  - bluefin/sudo-rs.bst
  - bluefin/sudo-linuxbrew-path.bst
  - bluefin/fprintd-system-auth.bst
  - bluefin/password-auth.bst
  - bluefin/fprintd-fingerprint-auth.bst
  - bluefin/oo7-passwd-pam.bst
  - bluefin/oo7-daemon-no-root.bst
  - bluefin/pam-u2f.bst
  # User units for the p11-kit server Flatpak apps use to reach smart cards.
  - bluefin/p11-kit-server-units.bst
  # efibootmgr and mokutil stay in every image: the Secure Boot tools in
  # the boot layer (oci/layers/boot-stack.bst) run them but cannot carry them.
  - bluefin/efibootmgr.bst
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/mokutil.bst
  - bluefin/xdg-terminal-exec.bst
  - bluefin/xdg-utils.bst
  - bluefin/xdg-native-messaging-proxy.bst
  - tuna/zen-native-messaging.bst
  # Passkeys in browsers, opt-in (tuna-desktop docs/passkeys.md).
  - tuna/credentialsd.bst
  - bluefin/nautilus-python.bst
  - bluefin/gnome-ponytail-daemon.bst
  # Restores the VTE typelibs the app-drop strips out (dakota#1022)
  - bluefin/vte.bst
  - bluefin/network.bst
  - bluefin/nfs-utils.bst
  # LDAP client library for SSSD, adcli and realmd (#116).
  - bluefin/openldap.bst
  # Active Directory join tool, used by realmd and SSSD (#116).
  - bluefin/adcli.bst
  # Domain join service behind `realm join` and Enterprise Login (#116).
  - bluefin/realmd.bst
  # Samba support libraries SSSD links against; sssd follows (#116).
  - bluefin/talloc.bst
  - bluefin/tevent.bst
  - bluefin/tdb.bst
  - bluefin/ldb.bst
  # SSSD's dhash and ini_config libraries (#116).
  - bluefin/ding-libs.bst
  # SSSD and sssd-kcm for FreeIPA, AD and LDAP logins (#116).
  - bluefin/sssd.bst
  # NSS and PAM wiring for SSSD (#116).
  - bluefin/nsswitch-sss.bst
  - bluefin/networkmanager-polkit.bst
  # GVfs already supplies AFC/MTP backends; AFC also needs the USB daemon.
  - bluefin/usbmuxd.bst
  # Driverless printing and scanning on IPP-over-USB devices.
  - bluefin/ipp-usb.bst
  # Exchange and Microsoft 365 backends for evolution-data-server, which
  # GNOME Calendar's Flatpak uses from the host (Fedora: evolution-ews-core).
  - bluefin/evolution-ews.bst
  - bluefin/ifuse.bst
  - bluefin/wireplumber-pcsp.bst
  - bluefin/alsa-utils.bst
  - bluefin/brlaser.bst
  - bluefin/powertop.bst
  # - bluefin/lsp-plugins-lv2.bst

  # Include things missing from the gnomeos base image
  - gnome-build-meta.bst:core-deps/fwupd.bst

  # system-monitor shell extension needs GTop-2.0.typelib; only reaches the image
  # transitively via gnome-control-center otherwise (projectbluefin/dakota#1163)
  - gnome-build-meta.bst:core-deps/libgtop.bst

  - bluefin/virtualization.bst

  - freedesktop-sdk.bst:components/containers-common.bst
  - freedesktop-sdk.bst:components/debuginfod.bst
  - freedesktop-sdk.bst:components/dmidecode.bst
  - freedesktop-sdk.bst:components/git-lfs.bst
  - freedesktop-sdk.bst:components/git.bst
  - freedesktop-sdk.bst:components/podman.bst
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/qemu-user.bst
  - freedesktop-sdk.bst:components/skopeo.bst
  - freedesktop-sdk.bst:components/flatpak-builder.bst

  - freedesktop-sdk.bst:components/bpf-maybe.bst
  - gnome-build-meta.bst:gnomeos-deps/bpftop.bst
  - gnome-build-meta.bst:core/sysprof-app.bst

  - bluefin/nicstat.bst
  - bluefin/tiptop.bst
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/numactl.bst
  - bluefin/sysstat.bst
  - bluefin/trace-cmd.bst

  - bluefin/distrobox.bst
  - bluefin/nspawn.bst
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/just.bst
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/wl-clipboard.bst
  - bluefin/waypipe.bst

  - bluefin/bindmounts.bst
  - bluefin/migrate-var-home-passwd.bst
  - tuna/pam-migrate.bst
  - tuna/pam-keyring-migrate.bst
  - tuna/flatpak-remote-migrate.bst
  - tuna/mimeapps-migrate.bst
  - tuna/systemd-links-migrate.bst
  - tuna/nvidia-migrate.bst
  - tuna/signing-migrate.bst
  - tuna/nsswitch-migrate.bst
  - tuna/etc-labels-migrate.bst
  - tuna/bluefin-cli-migrate.bst

  # Incus — system container and VM manager.
  - bluefin/incus.bst

  # VM guest agents; each starts only on its own hypervisor.
  - bluefin/qemu-guest-agent.bst
  - bluefin/hyperv-daemons.bst

  - bluefin/nethogs.bst
  - bluefin/lm-sensors.bst
  - freedesktop-sdk.bst:components/which.bst
  - bluefin/ddcutil.bst

(?):
- arch == "x86_64":
    depends:
      (>):
      - bluefin/intel-media-driver.bst
      # x86_64 only: the aarch64 kernel enables neither vmwgfx nor VMCI, so
      # display auto-resize, the reason to ship it, cannot work there yet.
      - bluefin/open-vm-tools.bst
# Apple Silicon: firmware handoff and the Stage 2 boot chain.
- aurora == true:
    depends:
      (>):
      - aurora/system.bst
