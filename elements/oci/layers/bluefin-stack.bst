kind: stack

depends:
  - bluefin/deps.bst
  - oci/os-release.bst

  - freedesktop-sdk.bst:components/linux-firmware.bst
  - core/ntsync-modules-load.bst
  # The kernel, modules and initramfs ship in the boot layer
  # (oci/layers/boot.bst), so this stack never depends on secure_boot_signing.

  - gnome-build-meta.bst:gnomeos-deps/bootc.bst
  - gnome-build-meta.bst:oci/integration/bootc-config.bst
  - freedesktop-sdk.bst:vm/config/useradd-default.bst
  - freedesktop-sdk.bst:vm/config/sudo.bst

# Gaming host stack + Flathub preinstalls, only with `-o gaming true`.
# Covers both variants: bluefin-nvidia-stack.bst depends on this stack.
(?):
- gaming == true:
    depends:
      (>):
      - gaming/deps.bst

public:
  bst:
    integration-commands:
      # Overwrite the zram-generator config from gnomeos-deps/zram-generator.bst.
      # An element-level override loses the staging-order overlap (see
      # .agents/skills/dakota-buildstream/SKILL.md); integration commands run after all staging,
      # so this is the deterministic winner. No [zramN] section = no zram device.
      - printf '# zram disabled; Dakota swaps via zswap + /var/swap/swapfile\n' > /usr/lib/systemd/zram-generator.conf
      # Drop gnomeos-deps/zswap-generator.bst. Its default swap file lives on
      # the read-only root at /swap and would duplicate /var/swap/swapfile.
      # The watermark sysctls it ships live in bluefin/zswap-config.bst.
      - rm -rf /usr/lib/systemd/system-generators/zswap-generator /usr/lib/zswap-generator /usr/lib/sysctl.d/50-zswap.conf

      # freedesktop-sdk builds cups without xdg-open in the build sandbox, so
      # cups.desktop defaults to `Exec=htmlview http://localhost:631/`. Ohio
      # ships /usr/bin/xdg-open (flatpak-xdg-utils) instead of htmlview.
      - |
        cups_desktop=/usr/share/applications/cups.desktop
        [ -f "$cups_desktop" ] || { echo "FATAL: $cups_desktop missing" >&2; exit 1; }
        [ -x /usr/bin/xdg-open ] || { echo "FATAL: /usr/bin/xdg-open missing" >&2; exit 1; }
        if grep -q '^Exec=htmlview ' "$cups_desktop"; then
          sed -i 's|^Exec=htmlview |Exec=xdg-open |' "$cups_desktop"
        fi
        grep -Eq '^Exec=(/usr/bin/)?xdg-open ' "$cups_desktop" || {
          echo "FATAL: $cups_desktop does not launch via xdg-open" >&2
          exit 1
        }

      # Normal use never opens a terminal, so the image's own command-line
      # programs stay out of the app grid and search. They still run from a
      # terminal, and apps people install themselves are not touched.
      # scripts/check_desktop_entries.py checks the composed image.
      - |
        for entry in $(grep -rliE '^Terminal *= *true *$' --include='*.desktop' /usr/share/applications || true); do
          sed -i -e '/^NoDisplay *=/d' -e '0,/^\[Desktop Entry\]/s//[Desktop Entry]\nNoDisplay=true/' "$entry"
        done

      # freedesktop-sdk's platform.bst pulls in components/libgamemode.bst, but
      # no Dakota variant ships the gamemoded daemon. Without it the client is
      # dead weight and `gamemoderun` fails on D-Bus activation, so drop the
      # whole client set. Flatpak apps use their own runtime copy.
      - rm -fv %{bindir}/gamemoderun %{libdir}/libgamemode.so* %{libdir}/libgamemodeauto.so*
      - rm -rfv %{datadir}/licenses/freedesktop-sdk/gamemode

      # systemd's stock tmpfiles.d assume a writable / and a real /srv. Here /
      # is read-only composefs and /srv links to var/srv (below), so every boot
      # logged '"/srv" already exists and is not a directory' and 'fchmod() of /
      # failed: Read-only file system' (tuna-os/ohio#593).
      # /srv error, reported upstream:
      # https://github.com/systemd/systemd/issues/45736
      # https://github.com/systemd/systemd/blob/main/tmpfiles.d/home.conf
      # Remove the home.conf deletion once the systemd in the freedesktop-sdk
      # junction no longer logs this error with its stock file on this layout.
      # / error: a read-only root alone does not cause it. The stock 'z / 555'
      # rule logs it when / has another mode, because systemd then has to change
      # the mode and cannot. Deliberately not sent to systemd. bootc discussion:
      # https://github.com/bootc-dev/bootc/pull/2571
      # https://github.com/systemd/systemd/blob/main/tmpfiles.d/root.conf
      # Remove the root.conf deletion once Ohio's composed root has mode 0555,
      # or otherwise logs no error with the stock 'z /' rule.
      # 'q /srv' is deleted, not pointed at /var/srv: 10-bootc.conf (from
      # bootc-config.bst) already creates that, and a second, different rule
      # is logged as a duplicate and ignored.
      - |
        home_conf=/usr/lib/tmpfiles.d/home.conf
        root_conf=/usr/lib/tmpfiles.d/root.conf
        bootc_conf=/usr/lib/tmpfiles.d/10-bootc.conf
        grep -q '^q /srv ' "$home_conf" || { echo "FATAL: no 'q /srv' line in $home_conf" >&2; exit 1; }
        grep -q '^z / ' "$root_conf" || { echo "FATAL: no 'z /' line in $root_conf" >&2; exit 1; }
        grep -q '^d /var/srv ' "$bootc_conf" || { echo "FATAL: no 'd /var/srv' line in $bootc_conf" >&2; exit 1; }
        sed -i '/^q \/srv /d' "$home_conf"
        sed -i '/^z \/ /d' "$root_conf"

      - rm -rfv /boot /run

      # Required for bootc to create the image
      - mkdir /boot
      - mkdir /run
      - mkdir /sysroot
      - mkdir /sysroot/ostree

      # Remove link paths first: ln -s nests inside an existing directory.
      - rm -rfv /home /root /opt /mnt /srv /var /ostree /usr/local
      # Mount points for bind mounts
      - mkdir /home /root
      - mkdir -p /var/home /var/roothome /var/opt /var/mnt /var/srv /var/tmp
      # Relative targets: bootc container lint rejects absolute ones.
      - ln -sT sysroot/ostree /ostree
      - ln -sT var/opt /opt
      - ln -sT var/mnt /mnt
      - ln -sT var/srv /srv
      - ln -sT ../var/usrlocal /usr/local

      - touch /etc/machine-id
