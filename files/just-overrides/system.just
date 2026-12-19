# vim: set ft=make :
# This file should only contain bluefin specific stuff

# Configure Bluefin-CLI Terminal Experience with Brew
[group('System')]
[no-exit-message]
bluefin-cli:
    @ublue-bling
    brew bundle --file=/usr/share/ublue-os/homebrew/cli.Brewfile

# alias for toggle-devmode
[group('System')]
devmode:
    @ujust toggle-devmode

# Manage Dakota developer tools (legacy name; never automatically disables them)
[group('System')]
toggle-devmode:
    @/usr/libexec/dakota-devmode menu

# Set up VMM and local libvirt together, or disable activation without removing data
[group('System')]
manage-virtualization:
    @/usr/libexec/dakota-devmode virtualization

# Install Virtual Machine Manager together with its working system libvirt backend
[group('System')]
setup-virtualization:
    @/usr/libexec/dakota-devmode setup

# Explicitly choose installed developer apps to remove, keeping their user data
[group('System')]
uninstall-dev-apps:
    @/usr/libexec/dakota-devmode uninstall

# Add or retry optional tools, including combined VMM/libvirt setup
[group('System')]
install-dev-tools:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "Dakota ships Podman, Distrobox, Git, Skopeo, and flatpak-builder in every image."
    echo "This setup offers optional IDEs, development apps, virtualization, and fonts; it does not install Docker."
    echo "No image switch, group changes, or reboot is needed."
    if [[ ! -t 0 || ! -t 1 ]]; then
        echo "Run ujust install-dev-tools in a terminal to choose optional tools." >&2
        exit 1
    fi
    # Keep optional installs independent so one failure does not block the other.
    status=0
    ujust install-dev-ides || status=$?
    ujust install-dev-flatpaks || status=$?
    if gum confirm "Include virtualization (Virtual Machine Manager + system libvirt)?"; then
        ujust setup-virtualization || status=$?
    fi
    ujust install-dev-fonts || status=$?
    if [ "$status" -ne 0 ]; then
        echo "Some optional tools could not be installed; use the retry commands above." >&2
        exit "$status"
    fi
    echo "Optional developer setup finished. Run ujust devmode again to add tools or retry."

# Compatibility entry point: Dakota no longer applies blanket developer groups
[group('System')]
dx-group:
    @echo "Rootless Podman does not require docker group membership."
    @echo "No group memberships were changed; no reboot is needed for this command."

# Choose optional IDEs from Homebrew and GNOME Builder from Flathub
[group('System')]
install-dev-ides:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ ! -t 0 || ! -t 1 ]]; then
        echo "Run ujust install-dev-ides in a terminal to choose IDEs." >&2
        exit 1
    fi
    echo "Use the arrow keys to navigate and x to select IDEs, then Enter to install."
    echo "Nothing is preselected. Press Escape or submit an empty selection to skip."
    echo "Homebrew options use ublue-os/tap; GNOME Builder uses the existing system Flathub remote."
    echo "JetBrains Toolbox manages IDE installations; it is not itself an IDE."
    options=("Visual Studio Code (Homebrew)" "Visual Studio Code Insiders (Homebrew)"
        "VSCodium (Homebrew)" "Antigravity IDE (Homebrew)")
    # These tap casks currently download x86_64-only builds.
    if [[ "$(uname -m)" == x86_64 ]]; then
        options+=("Zed (Homebrew)" "JetBrains Toolbox (Homebrew)")
    else
        echo "Zed and JetBrains Toolbox are omitted: their tap casks currently target x86_64."
    fi
    options+=("GNOME Builder (Flatpak)")
    if selections=$(gum choose --no-limit --selected="" --header="Choose optional IDEs" "${options[@]}"); then
        [[ -n "$selections" ]] || { echo "IDE installation skipped."; exit 0; }
    else
        choice_status=$?
        case "$choice_status" in
            1|130) echo "IDE installation skipped."; exit 0 ;;
            *) echo "IDE selection failed. Retry with: ujust install-dev-ides" >&2; exit "$choice_status" ;;
        esac
    fi
    failed=()
    while IFS= read -r selection; do
        case "$selection" in
            "Visual Studio Code (Homebrew)") cask=visual-studio-code-linux ;;
            "Visual Studio Code Insiders (Homebrew)") cask=visual-studio-code-linux@insiders ;;
            "VSCodium (Homebrew)") cask=vscodium-linux ;;
            "Antigravity IDE (Homebrew)") cask=antigravity-ide-linux ;;
            "Zed (Homebrew)") cask=zed-linux ;;
            "JetBrains Toolbox (Homebrew)") cask=jetbrains-toolbox-linux ;;
            "GNOME Builder (Flatpak)")
                if flatpak info --system org.gnome.Builder >/dev/null 2>&1 || flatpak info --user org.gnome.Builder >/dev/null 2>&1; then
                    echo "GNOME Builder is already installed; leaving it unchanged."
                elif ! /usr/libexec/dakota-devmode flatpak-install org.gnome.Builder; then
                    failed+=("$selection")
                fi
                continue
                ;;
            *) echo "Unknown IDE selection: $selection" >&2; failed+=("$selection"); continue ;;
        esac
        if /home/linuxbrew/.linuxbrew/bin/brew list --cask "ublue-os/tap/$cask" >/dev/null 2>&1; then
            echo "$selection is already installed; leaving it unchanged."
        elif ! /home/linuxbrew/.linuxbrew/bin/brew install --cask "ublue-os/tap/$cask"; then
            failed+=("$selection")
        fi
    done <<< "$selections"
    if [[ ${#failed[@]} -ne 0 ]]; then
        printf 'Could not install: %s\n' "${failed[@]}" >&2
        echo "Other selections were still attempted. Retry with: ujust install-dev-ides" >&2
        exit 1
    fi
    echo "Selected IDE setup finished. Existing IDEs and user settings were not removed."

# Install optional development Flatpaks (IDEs and virtualization are chosen separately)
[group('System')]
install-dev-flatpaks:
    @ADD_DEVMODE=1 ujust install-system-flatpaks 1 1

# Install optional accessibility, office, and other fonts through Homebrew
[group('System')]
install-dev-fonts:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "Includes OpenDyslexic Nerd Font (different family names from original OpenDyslexic)."
    echo "This does not remove original OpenDyslexic fonts or change application font selections."
    gum confirm "Install optional extra fonts through Homebrew?" || exit 0
    if brew bundle install --file=/usr/share/ublue-os/homebrew/dakota-fonts.Brewfile; then
        echo "Optional fonts installed."
    else
        status=$?
        echo "Optional font installation failed; some fonts may have installed." >&2
        echo "Developer tools are unaffected. Retry with: ujust install-dev-fonts" >&2
        exit "$status"
    fi

# Install system flatpaks for rebasers
[group('System')]
install-system-flatpaks $confirm="1" $dx_only="0":
    #!/usr/bin/env bash
    set -euo pipefail
    case "$confirm:$dx_only" in
        0:0|0:1|1:0|1:1) ;;
        *) echo "confirm and dx_only must be 0 or 1" >&2; exit 2 ;;
    esac
    if [ "${ADD_DEVMODE:-0}" == "1" ] || [ "$dx_only" == 1 ] ; then
        if [ "$confirm" != 0 ] ; then
            gum confirm "Install optional development Flatpaks?" || exit 0
        fi
        # Not brew bundle: its forced `flatpak install -y` forbids polkit from
        # asking for a password, which fails every install in a seatless session.
        if /usr/libexec/dakota-devmode flatpak-install --file "${TARGET_FLATPAK_FILE:-/usr/share/ublue-os/homebrew/dakota-dev-flatpaks.Brewfile}"; then
            echo "Optional development Flatpaks installed."
        else
            status=$?
            echo "Optional development Flatpak installation failed; some apps may have installed." >&2
            echo "Developer tools are unaffected. Retry with: ujust install-dev-flatpaks" >&2
            exit "$status"
        fi
    fi
    [ "$dx_only" == 1 ] && exit 0
    if [ "$confirm" != 0 ] ; then
        gum confirm "Install system flatpaks?" || exit 0
    fi
    /usr/libexec/dakota-devmode flatpak-install --file "${TARGET_FLATPAK_FILE:-/usr/share/ublue-os/homebrew/system-flatpaks.Brewfile}"

# Install default system flatpaks (alias for install-system-flatpaks)
# For additional applications, use ChairLift (Applications page)
[group('System')]
bluefin-apps:
    echo "Installing default system flatpaks..."
    @ujust install-system-flatpaks

alias switch-stream := rebase-helper
alias switch-streams := rebase-helper
alias rollback-helper := rebase-helper

# Switch Ohio stream, or roll back to the previous deployment
[group('System')]
rebase-helper:
    #!/usr/bin/bash
    set -euo pipefail
    if [[ ! -t 0 || ! -t 1 ]]; then
        echo "Run ujust rebase-helper in a terminal." >&2
        exit 1
    fi

    # Only Ohio's own signed repositories are offered, since /etc/containers/policy.json
    # requires Ohio's signature for them. Any other ref falls to the policy's
    # default, which checks no signature, so this helper offers nothing else.
    IMAGE="ghcr.io/tuna-os/ohio"
    # Written once per boot by ublue-booted-image.service; unprivileged
    # bootc status cannot report the booted ref.
    BOOTED_REF=""
    [[ -r /run/ublue-os/booted-image ]] && read -r BOOTED_REF < /run/ublue-os/booted-image
    if [[ "${BOOTED_REF}" =~ ^ghcr\.io/tuna-os/ohio-nvidia(:|@|$) ]]; then
        IMAGE="ghcr.io/tuna-os/ohio-nvidia"
    fi

    CUR_STREAM=""
    if [[ "${BOOTED_REF}" =~ ^${IMAGE}:(stable|testing)$ ]]; then
        CUR_STREAM="${BASH_REMATCH[1]}"
        echo "Current image: ${IMAGE}:${CUR_STREAM}"
    else
        echo "Current image: ${BOOTED_REF:-unknown} (not an Ohio stream)"
    fi

    reboot_prompt() {
        if gum confirm "Reboot now to finish?"; then
            systemctl reboot
        else
            echo "The change takes effect on the next reboot."
        fi
    }

    ACTION="$(gum choose --header="What would you like to do?" \
        "Switch stream" "Roll back to the previous deployment" "Cancel")" || exit 0
    case "${ACTION}" in
        "Roll back to the previous deployment")
            gum confirm "Boot the previous deployment on next reboot?" || exit 0
            sudo bootc rollback
            reboot_prompt
            exit 0
            ;;
        "Switch stream") ;;
        *) exit 0 ;;
    esac

    CHOICE="$(gum choose --header="Choose a stream" \
        "stable: tested releases promoted from testing" \
        "testing: daily builds that feed stable")" || exit 0
    NEW_STREAM="${CHOICE%%:*}"

    if [[ "${NEW_STREAM}" == "${CUR_STREAM}" ]]; then
        echo "Already on ${IMAGE}:${CUR_STREAM}; nothing to do."
        exit 0
    fi

    TARGET="${IMAGE}:${NEW_STREAM}"
    gum confirm "Switch to ${TARGET}?" || exit 0
    sudo bootc switch "${TARGET}"
    reboot_prompt

# Set up Secure Boot: install the signed boot chain and enroll Dakota's key
[group('System')]
enroll-secure-boot-key:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/dakota-secure-boot ]; then
        echo "This Dakota image is not signed for Secure Boot." >&2
        exit 1
    fi
    if [ ! -t 0 ]; then
        echo "Interactive terminal required" >&2
        exit 1
    fi
    sudo /usr/libexec/dakota-secure-boot enroll

# Show the Secure Boot setup: shim, boot entry, Dakota's key and lockdown
[group('System')]
secure-boot-status:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/dakota-secure-boot ]; then
        echo "This Dakota image is not signed for Secure Boot." >&2
        exit 1
    fi
    sudo /usr/libexec/dakota-secure-boot status

# Check whether this system meets Easy Anti-Cheat for Linux v2 requirements
[group('System')]
check-anticheat:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/dakota-secure-boot ]; then
        echo "This Dakota image is not signed for Secure Boot." >&2
        exit 1
    fi
    /usr/libexec/dakota-secure-boot check

# Allow per-process network statistics (Mission Center, nethogs) for all users
[group('System')]
toggle-network-monitoring:
    #!/usr/bin/env bash
    set -euo pipefail
    UNIT=usr-bin-nethogs.mount
    if [ ! -t 0 ]; then
        echo "Interactive terminal required" >&2
        exit 1
    fi
    if systemctl is-enabled --quiet "$UNIT" 2>/dev/null; then
        echo "Per-process network monitoring is enabled."
        gum confirm "Disable it?" || exit 0
        sudo systemctl disable --now "$UNIT"
        gum style --foreground 245 "Disabled. nethogs now needs sudo; restart Mission Center to apply."
    else
        echo "Per-process network monitoring is disabled."
        echo "Enabling lets every local user run nethogs with packet-capture access (cap_net_raw)."
        gum confirm "Enable it?" || exit 0
        sudo systemctl enable --now "$UNIT"
        gum style --foreground 82 "✓ Enabled. Restart Mission Center to see per-process network usage."
    fi

# Seal TPM disk unlock to the current boot state, after firmware or Secure Boot changes
[group('System')]
reseal-tpm-unlock:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/dakota-secure-boot ]; then
        echo "This Dakota image is not signed for Secure Boot." >&2
        exit 1
    fi
    sudo /usr/libexec/dakota-secure-boot reseal

# Show current kernel parameters and explain how to add persistent ones
[group('System')]
kargs:
    #!/usr/bin/env bash
    echo "=== Current kernel parameters ==="
    tr ' ' '\n' < /proc/cmdline
    echo ""
    echo "=== Adding persistent kernel parameters ==="
    echo "Dakota uses bootc with composefs — /usr is read-only so you cannot"
    echo "write to /usr/lib/bootc/kargs.d/ at runtime."
    echo ""
    echo "Options:"
    echo "  1. For a one-time test (lost on next upgrade):"
    echo "     Edit the current BLS entry in /boot/loader/entries/ and add"
    echo "     your parameter to the 'options' line, then reboot."
    echo ""
    echo "  2. For persistent kargs across upgrades, create a local image layer"
    echo "     with a file at /usr/lib/bootc/kargs.d/99-custom.toml containing:"
    echo "     [kargs]"
    echo "     append = [\"your.karg=value\"]"

# Mount a drive persistently using a systemd.mount unit
[group('System')]
mount-drive:
    #!/usr/bin/env bash
    set -e
    echo "This creates a systemd .mount unit in /etc/systemd/system/"
    echo "which survives upgrades. GNOME Disks cannot write /etc/fstab on Dakota."
    echo ""

    DEVICE=$(gum input --placeholder "/dev/nvme1n1p1 or UUID=xxxx-xxxx")
    [[ -z "$DEVICE" ]] && echo "No device entered." && exit 1

    MOUNTPOINT=$(gum input --placeholder "/mnt/data")
    [[ -z "$MOUNTPOINT" ]] && echo "No mountpoint entered." && exit 1

    FSTYPE=$(gum choose --header="Filesystem type?" "auto" "ext4" "btrfs" "xfs" "vfat" "ntfs")

    # systemd unit name is derived from mount point (/ → -, leading - dropped)
    UNIT_NAME="$(systemd-escape --path --suffix=mount "$MOUNTPOINT")"

    sudo mkdir -p "$MOUNTPOINT"
    sudo tee "/etc/systemd/system/${UNIT_NAME}" > /dev/null <<EOF
    [Unit]
    Description=Mount $DEVICE at $MOUNTPOINT

    [Mount]
    What=$DEVICE
    Where=$MOUNTPOINT
    Type=$FSTYPE
    Options=defaults

    [Install]
    WantedBy=multi-user.target
    EOF

    sudo systemctl daemon-reload
    sudo systemctl enable --now "$UNIT_NAME"
    echo "Mounted $DEVICE at $MOUNTPOINT and enabled on boot."

# Check /etc/pam.d for missing PAM modules (such as stale pam_lastlog.so after switching)
[group('System')]
check-pam:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/ohio-pam-migrate ]; then
        echo "ohio-pam-migrate is not installed on this image." >&2
        exit 1
    fi
    /usr/libexec/ohio-pam-migrate check

# Review, apply, or roll back PAM stale session module migrations
[group('System')]
migrate-pam action="apply":
    #!/usr/bin/env bash
    set -euo pipefail
    ACTION={{ quote(action) }}
    case "$ACTION" in
        apply|diff|check|rollback) ;;
        *) echo "action must be apply, diff, check, or rollback" >&2; exit 2 ;;
    esac
    if [ ! -x /usr/libexec/ohio-pam-migrate ]; then
        echo "ohio-pam-migrate is not installed on this image." >&2
        exit 1
    fi
    case "$ACTION" in
        check)
            exec /usr/libexec/ohio-pam-migrate check
            ;;
        diff)
            exec /usr/libexec/ohio-pam-migrate diff
            ;;
        apply)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-pam apply in a terminal." >&2
                exit 1
            fi
            set +e
            DIFF_OUT="$(/usr/libexec/ohio-pam-migrate diff 2>&1)"
            DIFF_RC=$?
            set -e
            printf '%s\n' "$DIFF_OUT"
            if [ "$DIFF_RC" -ne 0 ]; then
                exit "$DIFF_RC"
            fi
            if ! printf '%s\n' "$DIFF_OUT" | grep -q '^--- '; then
                exit 0
            fi
            gum confirm "Apply this reviewed PAM migration (backup saved under /var/lib/ohio/pam-backups)?" || exit 0
            sudo /usr/libexec/ohio-pam-migrate apply
            ;;
        rollback)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-pam rollback in a terminal." >&2
                exit 1
            fi
            gum confirm "Restore PAM configuration from the latest backup?" || exit 0
            sudo /usr/libexec/ohio-pam-migrate rollback
            ;;
    esac

# Check /etc/pam.d for obsolete pam_gnome_keyring.so references after switching
[group('System')]
check-pam-keyring:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/ohio-pam-keyring-migrate ]; then
        echo "ohio-pam-keyring-migrate is not installed on this image." >&2
        exit 1
    fi
    /usr/libexec/ohio-pam-keyring-migrate check

# Review, apply, or roll back pam_gnome_keyring.so PAM migrations
[group('System')]
migrate-pam-keyring action="apply":
    #!/usr/bin/env bash
    set -euo pipefail
    ACTION={{ quote(action) }}
    case "$ACTION" in
        apply|diff|check|rollback) ;;
        *) echo "action must be apply, diff, check, or rollback" >&2; exit 2 ;;
    esac
    if [ ! -x /usr/libexec/ohio-pam-keyring-migrate ]; then
        echo "ohio-pam-keyring-migrate is not installed on this image." >&2
        exit 1
    fi
    case "$ACTION" in
        check)
            exec /usr/libexec/ohio-pam-keyring-migrate check
            ;;
        diff)
            exec /usr/libexec/ohio-pam-keyring-migrate diff
            ;;
        apply)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-pam-keyring apply in a terminal." >&2
                exit 1
            fi
            set +e
            DIFF_OUT="$(/usr/libexec/ohio-pam-keyring-migrate diff 2>&1)"
            DIFF_RC=$?
            set -e
            printf '%s\n' "$DIFF_OUT"
            if [ "$DIFF_RC" -ne 0 ]; then
                exit "$DIFF_RC"
            fi
            if ! printf '%s\n' "$DIFF_OUT" | grep -q '^--- '; then
                exit 0
            fi
            gum confirm "Apply this reviewed keyring PAM migration (backup saved under /var/lib/ohio/pam-keyring-backups)?" || exit 0
            sudo /usr/libexec/ohio-pam-keyring-migrate apply
            ;;
        rollback)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-pam-keyring rollback in a terminal." >&2
                exit 1
            fi
            gum confirm "Restore keyring PAM configuration from the latest backup?" || exit 0
            sudo /usr/libexec/ohio-pam-keyring-migrate rollback
            ;;
    esac

# Check /etc for carried-over NVIDIA configs or dangling unit links when booted without NVIDIA drivers
[group('System')]
check-nvidia:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x /usr/libexec/ohio-nvidia-migrate ]; then
        echo "ohio-nvidia-migrate is not installed on this image." >&2
        exit 1
    fi
    /usr/libexec/ohio-nvidia-migrate check

# Review, apply, or roll back carried-over NVIDIA cleanup on non-NVIDIA Ohio
[group('System')]
migrate-nvidia action="apply":
    #!/usr/bin/env bash
    set -euo pipefail
    ACTION={{ quote(action) }}
    case "$ACTION" in
        apply|diff|check|rollback) ;;
        *) echo "action must be apply, diff, check, or rollback" >&2; exit 2 ;;
    esac
    if [ ! -x /usr/libexec/ohio-nvidia-migrate ]; then
        echo "ohio-nvidia-migrate is not installed on this image." >&2
        exit 1
    fi
    case "$ACTION" in
        check)
            exec /usr/libexec/ohio-nvidia-migrate check
            ;;
        diff)
            exec /usr/libexec/ohio-nvidia-migrate diff
            ;;
        apply)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-nvidia apply in a terminal." >&2
                exit 1
            fi
            set +e
            DIFF_OUT="$(/usr/libexec/ohio-nvidia-migrate diff 2>&1)"
            DIFF_RC=$?
            set -e
            printf '%s\n' "$DIFF_OUT"
            if [ "$DIFF_RC" -ne 0 ]; then
                exit "$DIFF_RC"
            fi
            if [ "$DIFF_OUT" = "ohio-nvidia-migrate: no NVIDIA cleanup needed." ]; then
                exit 0
            fi
            gum confirm "Remove carried-over stock NVIDIA files/links (backup saved under /var/lib/ohio/nvidia-backups)?" || exit 0
            sudo /usr/libexec/ohio-nvidia-migrate apply
            ;;
        rollback)
            if [[ ! -t 0 || ! -t 1 ]]; then
                echo "Run ujust migrate-nvidia rollback in a terminal." >&2
                exit 1
            fi
            gum confirm "Restore carried-over NVIDIA files/links from the latest backup?" || exit 0
            sudo /usr/libexec/ohio-nvidia-migrate rollback
            ;;
    esac
