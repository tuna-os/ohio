# vim: set ft=make :
# This file should only contain bluefin specific stuff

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

# Turn system virtualisation (libvirt "QEMU/KVM" connection) on or off
[group('System')]
toggle-virtualisation:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -t 0 ]; then
        echo "Interactive terminal required" >&2
        exit 1
    fi
    # libvirt's modular daemons, local sockets only (no virtproxyd, TCP or TLS):
    # https://libvirt.org/daemons.html
    sockets=()
    services=()
    for driver in qemu interface network nodedev nwfilter secret storage; do
        sockets+=("virt${driver}d.socket" "virt${driver}d-ro.socket" "virt${driver}d-admin.socket")
        services+=("virt${driver}d.service")
    done
    sockets+=(virtlogd.socket virtlogd-admin.socket virtlockd.socket virtlockd-admin.socket)
    services+=(virtlogd.service virtlockd.service)
    # Never enabled here, but a hand-made setup may have enabled them: the
    # monolithic libvirtd (it conflicts with the modular daemons) and the proxy.
    monolithic=(libvirtd.service)
    proxy=(virtproxyd.service)
    for suffix in "" -ro -admin -tcp -tls; do
        monolithic+=("libvirtd${suffix}.socket")
        proxy+=("virtproxyd${suffix}.socket")
    done
    any_enabled() {
        local unit
        for unit in "$@"; do
            if systemctl is-enabled --quiet "$unit" 2>/dev/null; then return 0; fi
        done
        return 1
    }
    all_sockets=1
    for unit in "${sockets[@]}"; do
        any_enabled "$unit" || all_sockets=0
    done
    if [ "$all_sockets" = 1 ]; then
        echo "System virtualisation is enabled."
        echo "Shut down system virtual machines before disabling it."
        gum confirm "Disable it?" || exit 0
        # Services too: an enabled one starts its sockets again at the next boot.
        sudo systemctl disable --now "${sockets[@]}" "${services[@]}" "${monolithic[@]}" "${proxy[@]}"
        gum style --foreground 245 "Disabled. Virtual machines, disks and networks were not removed."
        exit 0
    fi
    if any_enabled "${monolithic[@]}"; then
        echo "The monolithic libvirtd is enabled. It conflicts with the modular daemons."
        echo "Shut down system virtual machines before replacing it."
        gum confirm "Replace it with the modular daemons?" || exit 0
        sudo systemctl disable --now "${monolithic[@]}"
    elif any_enabled "${sockets[@]}" "${services[@]}" "${proxy[@]}"; then
        echo "System virtualisation is only partly enabled."
        gum confirm "Enable the rest?" || exit 0
    else
        echo "System virtualisation is disabled."
        gum confirm "Enable it?" || exit 0
    fi
    sudo systemctl enable --now "${sockets[@]}"
    gum style --foreground 82 "✓ Enabled. virt-manager's QEMU/KVM connection may ask for an administrator password."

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
