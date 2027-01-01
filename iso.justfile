# Live ISO and install-test recipes, ported from tuna-os/tromso's iso.justfile.
# Imported by the root Justfile (one root Justfile only: just >= 1.30 refuses
# a Justfile/justfile pair). See docs/tunaos-live-iso.md.
#
#   just iso-sd-boot ohio                 # build output/ohio-live.iso
#   just debug=1 iso-sd-boot ohio         # debug ISO (SSH: liveuser/live)
#   just plain-test-qemu ohio             # plain install e2e on that ISO
#   just luks-test-qemu ohio              # LUKS install e2e on that ISO

# Output directory for built ISOs and intermediate artifacts.
# Override with: just output_dir=/your/path iso-sd-boot ohio
output_dir := "output"

# Set to 1 to enable SSH in the live session for debugging.
# Example: just debug=1 output_dir=/tmp/out iso-sd-boot ohio
# Never use debug=1 for production/release ISOs.
debug := "0"

# Accepted for compatibility with tromso's recipes; the tuna-os Flatpak remote
# publishes one installer branch (master), whatever this says.
installer_channel := "stable"

# Keep the installed update channel separate from an immutable build source.
export TUNA_UPDATE_REF := env("TUNA_UPDATE_REF", "")

# LUKS passphrase used by luks-install for testing.
luks-passphrase := "testpassphrase"

# Squashfs compression preset:
#   fast    (default) — zstd level 3,  128K blocks — quick local builds/CI
#   release           — zstd level 15, 1M blocks   — ~20% smaller, ~5× slower
# Example: just compression=release iso-sd-boot ohio
compression := "fast"

# Build the ISO in the background, detached from the terminal session.
# Logs are written to {{output_dir}}/build.log and tailed live.
# Usage: just build-bg ohio
build-bg target:
    #!/usr/bin/bash
    set -euo pipefail
    mkdir -p {{output_dir}}
    LOG=$(realpath {{output_dir}})/build.log
    echo "Starting background build → ${LOG}"
    setsid sudo just \
        debug={{debug}} \
        installer_channel={{installer_channel}} \
        output_dir={{output_dir}} \
        compression={{compression}} \
        iso-sd-boot {{target}} \
        > "${LOG}" 2>&1 &
    disown $!
    echo "Build PID $! — tailing log (Ctrl-C is safe, build continues)"
    tail -f "${LOG}"

container target base_image="":
    #!/usr/bin/bash
    set -euo pipefail
    PAYLOAD_REF=$(tr -d '[:space:]' < "{{target}}/payload_ref")
    BASE_IMAGE="{{base_image}}"
    if [[ -z "$BASE_IMAGE" ]]; then
        PAYLOAD_PINNED=$(sudo skopeo inspect "docker://${PAYLOAD_REF}" | jq -er '.Name + "@" + .Digest')
        BASE_IMAGE=$(sudo bash scripts/prepare-payload.sh "$PAYLOAD_PINNED" "{{target}}")
    fi

    # net_admin and no AppArmor profile: flatpak's bwrap sandbox for apps with
    # extra data (install-flatpaks.sh) sets up its own network and mounts.
    sudo podman build --cap-add sys_admin,net_admin --security-opt label=disable \
        --security-opt apparmor=unconfined \
        --layers \
        --build-context branding=files/branding/generated \
        --build-arg BASE_IMAGE="$BASE_IMAGE" \
        --build-arg DEBUG={{debug}} \
        --build-arg INSTALLER_CHANNEL={{installer_channel}} \
        -t {{target}}-installer ./{{target}}

# Build a systemd-boot UEFI live ISO for the given target.
#
# Uses a two-container approach:
#   1. localhost/<target>-installer — the live environment (3-stage Containerfile)
#   2. <target>/src/build-iso.sh on the host — squashfs + ESP + xorriso
#
# Output: output/<target>-live.iso
iso-sd-boot target:
    #!/usr/bin/bash
    set -euo pipefail

    PAYLOAD_REF=$(tr -d '[:space:]' < "{{target}}/payload_ref")
    PAYLOAD_PINNED=$(sudo skopeo inspect "docker://${PAYLOAD_REF}" | jq -er '.Name + "@" + .Digest')
    UPDATE_REF="${TUNA_UPDATE_REF:-$PAYLOAD_REF}"
    printf -v UPDATE_REF_Q '%q' "$UPDATE_REF"
    PAYLOAD_PREPARED=$(sudo bash scripts/prepare-payload.sh "$PAYLOAD_PINNED" "{{target}}")
    just debug={{debug}} installer_channel={{installer_channel}} container {{target}} "$PAYLOAD_PREPARED"
    mkdir -p {{output_dir}}
    OUTPUT_DIR=$(realpath "{{output_dir}}")

    if [[ $(id -u) -eq 0 ]]; then
        _ns()    { bash -c "$1"; }
        _ns_rm() { rm -rf "$@"; }
    else
        _ns()    { podman unshare bash -c "$1"; }
        _ns_rm() { podman unshare rm -rf "$@"; }
    fi

    SQUASHFS="${OUTPUT_DIR}/{{target}}-rootfs.sfs"
    BOOT_TAR="${OUTPUT_DIR}/{{target}}-boot-files.tar"
    SQUASHFS_ROOT="${OUTPUT_DIR}/{{target}}-sfs-root"
    trap "rm -f '${SQUASHFS}' '${BOOT_TAR}'; _ns_rm '${SQUASHFS_ROOT}' 2>/dev/null || true" EXIT
    echo "Building squashfs and boot tar from localhost/{{target}}-installer..."
    _ns "
        set -euo pipefail
        MOUNT=\$(podman image mount localhost/{{target}}-installer)
        PATH=/usr/sbin:/usr/bin:/home/linuxbrew/.linuxbrew/bin:\$PATH

        SQUASHFS_ROOT='${SQUASHFS_ROOT}'
        echo 'Building unified squashfs source tree...'
        mkdir -p \"\${SQUASHFS_ROOT}\"
        cp -a --reflink=auto \"\${MOUNT}/.\" \"\${SQUASHFS_ROOT}/\" 2>/dev/null || \
            cp -a \"\${MOUNT}/.\" \"\${SQUASHFS_ROOT}/\"
        # Reuse the source-only flattened base prepared above. Composefs
        # payloads must be squashed (Dakota payload-oci.sh); exporting the
        # original layer stack bypasses that required preparation.
        # Never also embed a VFS graphroot: media-input names this OCI layout.
        bash scripts/embed-oci-payload.sh 'containers-storage:${PAYLOAD_PREPARED}' ${UPDATE_REF_Q} \"\${SQUASHFS_ROOT}\"
        # The live hostname goes into the tree itself. The container build leaves
        # /etc/hostname empty, and with no static name a DHCP or reverse-DNS
        # name replaces the default one (#495).
        . files/branding/generated/branding.env
        printf '%s\\n' \"\${SIBLING_LIVE_HOSTNAME:?}\" > \"\${SQUASHFS_ROOT}/etc/hostname\"
        mkdir -p \"\${SQUASHFS_ROOT}/proc\" \"\${SQUASHFS_ROOT}/sys\" \"\${SQUASHFS_ROOT}/dev\"

        SFS_LEVEL=3; SFS_BLOCK=131072
        [[ '{{compression}}' == 'release' ]] && { SFS_LEVEL=15; SFS_BLOCK=1048576; }
        mksquashfs \"\${SQUASHFS_ROOT}\" '${SQUASHFS}' \
            -noappend -comp zstd -Xcompression-level \${SFS_LEVEL} -b \${SFS_BLOCK} \
            -processors 4 \
            -wildcards -e 'proc/*' -e 'sys/*' -e 'dev/*' -e 'run/*' -e 'tmp/*'

        rm -rf \"\${SQUASHFS_ROOT}\"

        tar -C \"\$MOUNT\" \
            -cf '${BOOT_TAR}' \
            ./usr/lib/modules \
            ./usr/lib/systemd/boot/efi
        podman image umount localhost/{{target}}-installer
    "

    TMPDIR="${OUTPUT_DIR}" \
    PATH="/usr/sbin:/usr/bin:/home/linuxbrew/.linuxbrew/bin:${PATH}" \
        bash "{{target}}/src/build-iso.sh" "${BOOT_TAR}" "${SQUASHFS}" "${OUTPUT_DIR}/{{target}}-live.iso"
    printf '%s\n' "$PAYLOAD_PINNED" > "${OUTPUT_DIR}/{{target}}-payload-ref"

    echo "ISO ready: ${OUTPUT_DIR}/{{target}}-live.iso"

# Boot a built ISO in QEMU via UEFI (OVMF) with serial console output on stdout.
# Exit: Ctrl-A then X
boot-iso-serial target:
    #!/usr/bin/bash
    set -euo pipefail
    QEMU=$(command -v /usr/libexec/qemu-kvm /usr/bin/qemu-kvm \
               /usr/bin/qemu-system-x86_64 2>/dev/null | head -1)
    [[ -z "$QEMU" ]] && { echo "qemu-kvm / qemu-system-x86_64 not found" >&2; exit 1; }
    ISO=$(ls \
        {{output_dir}}/{{target}}-live.iso \
        2>/dev/null | head -1 || true)
    if [[ -z "$ISO" ]]; then
        echo "No ISO found for '{{target}}' — run: just iso-sd-boot {{target}}" >&2
        exit 1
    fi

    OVMF_CODE=""
    for f in \
        /usr/share/OVMF/OVMF_CODE.fd \
        /usr/share/edk2/ovmf/OVMF_CODE.fd \
        /usr/share/edk2-ovmf/x64/OVMF_CODE.fd \
        /usr/share/ovmf/OVMF.fd; do
        [[ -f "$f" ]] && { OVMF_CODE="$f"; break; }
    done
    OVMF_VARS_SRC=""
    for f in \
        /usr/share/OVMF/OVMF_VARS.fd \
        /usr/share/edk2/ovmf/OVMF_VARS.fd \
        /usr/share/edk2-ovmf/x64/OVMF_VARS.fd; do
        [[ -f "$f" ]] && { OVMF_VARS_SRC="$f"; break; }
    done
    if [[ -z "$OVMF_CODE" ]]; then
        echo "OVMF firmware not found — install edk2-ovmf or ovmf" >&2
        exit 1
    fi

    OVMF_VARS=$(mktemp /tmp/OVMF_VARS.XXXXXX.fd)
    [[ -n "$OVMF_VARS_SRC" ]] && cp "${OVMF_VARS_SRC}" "${OVMF_VARS}"
    trap "rm -f ${OVMF_VARS}" EXIT

    echo "Booting ${ISO} via UEFI — serial console below (Ctrl-A X to quit)"
    echo "SSH available on localhost:2222 (user: liveuser, password: live) if built with debug=1"
    sudo "$QEMU" \
        -machine q35 \
        -m 4096 \
        -accel kvm \
        -cpu host \
        -smp 4 \
        -drive if=pflash,format=raw,readonly=on,file="${OVMF_CODE}" \
        -drive if=pflash,format=raw,file="${OVMF_VARS}" \
        -drive if=none,id=live-disk,file="${ISO}",media=cdrom,format=raw,readonly=on \
        -device virtio-scsi-pci,id=scsi \
        -device scsi-cd,drive=live-disk \
        -net nic,model=virtio -net user,hostfwd=tcp::2222-:22 \
        -serial mon:stdio \
        -device virtio-vga \
        -display none \
        -no-reboot

# Boot ISO with VNC display (to see the Tuna session)
boot-iso-vnc target:
    #!/usr/bin/bash
    set -euo pipefail
    QEMU=$(command -v /usr/libexec/qemu-kvm /usr/bin/qemu-kvm \
               /usr/bin/qemu-system-x86_64 2>/dev/null | head -1)
    [[ -z "$QEMU" ]] && { echo "qemu-kvm / qemu-system-x86_64 not found" >&2; exit 1; }
    ISO=$(ls {{output_dir}}/{{target}}-live.iso 2>/dev/null | head -1 || true)
    if [[ -z "$ISO" ]]; then
        echo "No ISO found — run: just iso-sd-boot {{target}}" >&2; exit 1
    fi

    OVMF_CODE=""
    for f in /usr/share/OVMF/OVMF_CODE.fd /usr/share/edk2/ovmf/OVMF_CODE.fd \
              /usr/share/edk2-ovmf/x64/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd; do
        [[ -f "$f" ]] && { OVMF_CODE="$f"; break; }
    done
    OVMF_VARS=$(mktemp /tmp/OVMF_VARS.XXXXXX.fd)
    for f in /usr/share/OVMF/OVMF_VARS.fd /usr/share/edk2/ovmf/OVMF_VARS.fd \
              /usr/share/edk2-ovmf/x64/OVMF_VARS.fd; do
        [[ -f "$f" ]] && { cp "$f" "${OVMF_VARS}"; break; }
    done
    [[ -z "$OVMF_CODE" ]] && { echo "OVMF firmware not found" >&2; exit 1; }
    trap "rm -f ${OVMF_VARS}" EXIT

    echo "Booting ${ISO}"
    echo "  VNC:    vncviewer 127.0.0.1:5910  (display :10)"
    echo "  Serial: telnet 127.0.0.1 4445"
    echo "  SSH:    ssh -p 2222 liveuser@127.0.0.1  (debug=1 only)"
    sudo "$QEMU" \
        -machine q35 -cpu host -m 4096 -smp 4 -accel kvm \
        -drive if=pflash,format=raw,readonly=on,file="${OVMF_CODE}" \
        -drive if=pflash,format=raw,file="${OVMF_VARS}" \
        -drive if=none,id=live-disk,file="${ISO}",media=cdrom,format=raw,readonly=on \
        -device virtio-scsi-pci,id=scsi \
        -device scsi-cd,drive=live-disk \
        -device virtio-vga \
        -display vnc=127.0.0.1:10 \
        -device virtio-net-pci,netdev=net0 \
        -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 \
        -serial telnet:127.0.0.1:4445,server,nowait \
        -no-reboot

# ─────────────────────────────────────────────────────────────────────────────
# LUKS install end-to-end test (ported from tuna-os/tromso, after projectbluefin/dakota-iso)
# ─────────────────────────────────────────────────────────────────────────────
#
# Full CI test sequence:
#   just debug=1 iso-sd-boot ohio
#   just luks-test-qemu ohio
#
# Or step-by-step:
#   just luks-boot-qemu-live ohio       # boot live ISO in QEMU (daemonized)
#   just luks-install-qemu ohio         # SSH fisherman install
#   just luks-boot-qemu-installed ohio  # reboot QEMU into installed disk
#   just luks-unlock-qemu ohio          # send passphrase via QEMU monitor

# QEMU memory (MiB) / vCPUs for the e2e test VMs.
qemu-mem := "8192"
qemu-smp := "4"

# QEMU install disk path (override with: just luks-qemu-disk=/path/disk.qcow2 ...)
luks-qemu-disk := "/var/tmp/ohio-luks-install.qcow2"
# Scratch disk mounted over /var/tmp inside the live VM — prevents ENOSPC
# during OCI blob extraction (overlay tmpfs is small).
luks-scratch-disk := "/var/tmp/ohio-luks-scratch.img"

# QEMU monitor sockets and serial logs
luks-qemu-monitor-live := "/tmp/ohio-qemu-live.sock"
luks-qemu-monitor-installed := "/tmp/ohio-qemu-installed.sock"
luks-qemu-serial-live := "/tmp/ohio-qemu-live-serial.log"
luks-qemu-serial-installed := "/tmp/ohio-qemu-installed-serial.log"

# SSH port for QEMU SLIRP forwarding
luks-qemu-ssh-port := "2222"
# The installed system's sshd, forwarded for the desktop proof (sshd is enabled
# only by scripts/desktop-proof-prepare.sh; otherwise nothing listens).
installed-ssh-port := "2223"

# Full end-to-end test: build the ISO then run the LUKS install + boot test.
# (Named iso-e2e: the root Justfile already has Dakota's `e2e`.)
# Usage: just debug=1 iso-e2e ohio
iso-e2e target:
    #!/usr/bin/bash
    set -euo pipefail
    echo "=== Step 1/2: Building ISO (debug={{debug}}, installer_channel={{installer_channel}}) ==="
    just debug={{debug}} installer_channel={{installer_channel}} output_dir={{output_dir}} iso-sd-boot {{target}}
    echo "=== Step 2/2: LUKS end-to-end test ==="
    rm -f /var/tmp/ohio-luks-install-*.qcow2 /var/tmp/ohio-luks-scratch-*.img \
               "{{luks-qemu-monitor-live}}" "{{luks-qemu-monitor-installed}}" \
               "{{luks-qemu-serial-live}}" "{{luks-qemu-serial-installed}}"
    just luks-test-qemu {{target}}

# Run the full LUKS end-to-end test in QEMU (CI entry point).
# Builds nothing — expects the ISO to already exist in {{output_dir}}.
luks-test-qemu target installer_channel="stable":
    #!/usr/bin/bash
    set -euo pipefail
    DISK="/var/tmp/ohio-luks-install-{{target}}-{{installer_channel}}.qcow2"
    SCRATCH="/var/tmp/ohio-luks-scratch-{{target}}-{{installer_channel}}.img"
    just luks-qemu-disk="$DISK" luks-scratch-disk="$SCRATCH" \
         luks-qemu-monitor-live="{{luks-qemu-monitor-live}}" \
         luks-qemu-serial-live="{{luks-qemu-serial-live}}" \
         luks-boot-qemu-live {{target}}
    just luks-qemu-ssh-port={{luks-qemu-ssh-port}} luks-install-qemu {{target}}
    just luks-qemu-disk="$DISK" luks-scratch-disk="$SCRATCH" \
         luks-qemu-monitor-installed="{{luks-qemu-monitor-installed}}" \
         luks-qemu-serial-installed="{{luks-qemu-serial-installed}}" \
         luks-boot-qemu-installed {{target}}
    just luks-qemu-monitor-installed={{luks-qemu-monitor-installed}} \
         luks-qemu-serial-installed={{luks-qemu-serial-installed}} \
         luks-unlock-qemu {{target}}

# Boot the live ISO in QEMU (daemonized) with a blank install disk attached.
luks-boot-qemu-live target:
    #!/usr/bin/bash
    set -euo pipefail
    QEMU=$(command -v /usr/libexec/qemu-kvm /usr/bin/qemu-kvm \
               /usr/bin/qemu-system-x86_64 2>/dev/null | head -1)
    [[ -z "$QEMU" ]] && { echo "qemu-kvm / qemu-system-x86_64 not found" >&2; exit 1; }
    ISO=$(ls {{output_dir}}/{{target}}-live.iso 2>/dev/null | head -1 || true)
    if [[ -z "$ISO" ]]; then
        echo "No ISO found — run: just debug=1 iso-sd-boot {{target}}" >&2
        exit 1
    fi

    OVMF_CODE=""; OVMF_VARS=""
    for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd \
              /usr/share/edk2/ovmf/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd; do
        [[ -f "$f" ]] && { OVMF_CODE="$f"; break; }
    done
    for f in /usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_VARS.fd \
              /usr/share/edk2/ovmf/OVMF_VARS.fd; do
        if [[ -f "$f" ]]; then cp "$f" /var/tmp/ohio-qemu-live-vars.fd; OVMF_VARS=/var/tmp/ohio-qemu-live-vars.fd; break; fi
    done
    [[ -z "$OVMF_CODE" ]] && { echo "OVMF firmware not found" >&2; exit 1; }

    [[ -f "{{luks-qemu-disk}}" ]] || qemu-img create -f qcow2 "{{luks-qemu-disk}}" 64G
    [[ -f "{{luks-scratch-disk}}" ]] || truncate -s 16G "{{luks-scratch-disk}}"
    rm -f "{{luks-qemu-monitor-live}}" "{{luks-qemu-serial-live}}"

    echo "Booting live ISO: $ISO"
    # KVM access: try direct, then sudo, then fall back to TCG
    QEMU_ACCEL="-accel kvm"
    QEMU_PREFIX=""
    if ! test -r /dev/kvm 2>/dev/null; then
        if sudo test -r /dev/kvm 2>/dev/null; then
            echo "Using sudo for KVM access"
            QEMU_PREFIX="sudo"
        else
            echo "KVM not available, falling back to TCG emulation (slower)"
            QEMU_ACCEL="-accel tcg,thread=multi"
            QEMU_PREFIX=""
        fi
    fi
    CPU_FLAG="-cpu host"
    if [[ "$QEMU_ACCEL" =~ tcg ]]; then
        CPU_FLAG="-cpu qemu64"
    fi
    $QEMU_PREFIX "$QEMU" \
        -machine q35 $CPU_FLAG -m {{qemu-mem}} -smp {{qemu-smp}} $QEMU_ACCEL \
        -drive "if=pflash,format=raw,readonly=on,file=${OVMF_CODE}" \
        -drive "if=pflash,format=raw,file=${OVMF_VARS}" \
        -drive "if=none,id=iso,file=${ISO},media=cdrom,readonly=on,format=raw" \
        -device virtio-scsi-pci,id=scsi \
        -device scsi-cd,drive=iso \
        -drive "if=none,id=disk,file={{luks-qemu-disk}},format=qcow2" \
        -device virtio-blk-pci,drive=disk \
        -drive "if=none,id=scratch,file={{luks-scratch-disk}},format=raw,cache=unsafe" \
        -device virtio-blk-pci,drive=scratch \
        -netdev "user,id=net0,hostfwd=tcp::{{luks-qemu-ssh-port}}-:22" \
        -device virtio-net-pci,netdev=net0 \
        -monitor "unix:{{luks-qemu-monitor-live}},server,nowait" \
        -serial "file:{{luks-qemu-serial-live}}" \
        -device virtio-vga \
        -display none \
        -daemonize
    echo "Live QEMU started (monitor: {{luks-qemu-monitor-live}})"

    SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5 -o PreferredAuthentications=password"
    echo "Waiting for live environment on port {{luks-qemu-ssh-port}}..."
    # Ready when the serial marker appears OR SSH connects (debug=1 builds).
    for i in $(seq 1 60); do
        if grep -q "OHIO_LIVE_READY" "{{luks-qemu-serial-live}}" 2>/dev/null; then
            echo "Live environment ready (serial marker seen)"
            break
        fi
        if sshpass -p live ssh $SSH_OPTS liveuser@127.0.0.1 -p {{luks-qemu-ssh-port}} true 2>/dev/null; then
            echo "Live environment ready (SSH connected)"
            break
        fi
        [[ "$i" -eq 60 ]] && { echo "ERROR: live env not ready after 5m"; tail -30 "{{luks-qemu-serial-live}}" || true; exit 1; }
        sleep 5
    done

    # Wait for the live boot GUI to render and stabilize before screenshotting
    sudo python3 "{{target}}/src/luks-unlock.py" wait-live \
        "{{luks-qemu-monitor-live}}" \
        "/tmp/luks-screenshot-live.ppm"

# Run fisherman LUKS install via SSH into the live QEMU VM.
luks-install-qemu target:
    ./scripts/luks-install-qemu.sh "{{target}}" "{{luks-passphrase}}" "{{luks-qemu-ssh-port}}" "{{luks-qemu-monitor-live}}"

# Boot the installed disk in QEMU (no ISO). Called after luks-install-qemu.
luks-boot-qemu-installed target:
    #!/usr/bin/bash
    set -euo pipefail
    QEMU=$(command -v /usr/libexec/qemu-kvm /usr/bin/qemu-kvm \
               /usr/bin/qemu-system-x86_64 2>/dev/null | head -1)
    [[ -z "$QEMU" ]] && { echo "qemu-kvm / qemu-system-x86_64 not found" >&2; exit 1; }
    OVMF_CODE=""; OVMF_VARS=""
    for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd \
              /usr/share/edk2/ovmf/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd; do
        [[ -f "$f" ]] && { OVMF_CODE="$f"; break; }
    done
    for f in /usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_VARS.fd \
              /usr/share/edk2/ovmf/OVMF_VARS.fd; do
        if [[ -f "$f" ]]; then cp "$f" /var/tmp/ohio-qemu-installed-vars.fd; OVMF_VARS=/var/tmp/ohio-qemu-installed-vars.fd; break; fi
    done
    [[ -z "$OVMF_CODE" ]] && { echo "OVMF firmware not found" >&2; exit 1; }

    rm -f "{{luks-qemu-monitor-installed}}" "{{luks-qemu-serial-installed}}"

    echo "Booting installed disk: {{luks-qemu-disk}}"
    # Wait for the live QEMU holding this disk to exit before rebooting it.
    DISK_PATTERN="$(echo '{{luks-qemu-disk}}' | sed 's/\./\\./g')"
    for i in {1..15}; do
        if ! sudo pgrep -f "qemu-system.*${DISK_PATTERN}" >/dev/null 2>&1; then
            break
        fi
        echo "Waiting for live QEMU to exit (attempt $i)..."
        sleep 2
    done
    QEMU_ACCEL="-accel kvm"
    QEMU_PREFIX=""
    if ! test -r /dev/kvm 2>/dev/null; then
        if sudo test -r /dev/kvm 2>/dev/null; then
            echo "Using sudo for KVM access"
            QEMU_PREFIX="sudo"
        else
            echo "KVM not available, falling back to TCG emulation (slower)"
            QEMU_ACCEL="-accel tcg,thread=multi"
            QEMU_PREFIX=""
        fi
    fi
    CPU_FLAG="-cpu host"
    if [[ "$QEMU_ACCEL" =~ tcg ]]; then
        CPU_FLAG="-cpu qemu64"
    fi
    $QEMU_PREFIX "$QEMU" \
        -machine q35 $CPU_FLAG -m {{qemu-mem}} -smp {{qemu-smp}} $QEMU_ACCEL \
        -drive "if=pflash,format=raw,readonly=on,file=${OVMF_CODE}" \
        -drive "if=pflash,format=raw,file=${OVMF_VARS}" \
        -drive "if=none,id=disk,file={{luks-qemu-disk}},format=qcow2" \
        -device virtio-blk-pci,drive=disk \
        -netdev "user,id=net0,hostfwd=tcp::{{installed-ssh-port}}-:22" \
        -device virtio-net-pci,netdev=net0 \
        -monitor "unix:{{luks-qemu-monitor-installed}},server,nowait" \
        -serial "file:{{luks-qemu-serial-installed}}" \
        -device virtio-vga \
        -audiodev none,id=snd0 -device ich9-intel-hda -device hda-output,audiodev=snd0 \
        -display none \
        -daemonize ${OHIO_INSTALLED_QEMU_ARGS:-}
    echo "Installed QEMU started (monitor: {{luks-qemu-monitor-installed}})"

    for i in $(seq 1 15); do
        [[ -S "{{luks-qemu-monitor-installed}}" ]] && break
        sleep 2
    done

# Send LUKS passphrase to installed QEMU VM via monitor screendump + sendkey.
# Polls screendump size to detect Plymouth takeover, then injects keystrokes.
luks-unlock-qemu target:
    #!/usr/bin/bash
    set -euo pipefail
    PASSPHRASE="{{luks-passphrase}}"
    # The theme's watermark flattened onto black, for luks-unlock.py to find the
    # graphical splash. The second is bgrt's, for payloads published before the
    # `ohio` theme (see luks-unlock.py).
    WATERMARKS=()
    for png in files/plymouth/ohio/watermark.png files/plymouth/ohio-boot-logo.png; do
        ppm=$(mktemp --suffix=.ppm)
        convert "$png" -background black -alpha remove -alpha off -depth 8 "ppm:$ppm"
        WATERMARKS+=("$ppm")
    done
    WATERMARK=$(IFS=:; echo "${WATERMARKS[*]}")
    # The theme's passphrase box: how the prompt is seen on an animated splash.
    ENTRY=$(mktemp --suffix=.ppm)
    convert files/plymouth/ohio/entry.png -background black -alpha remove -alpha off -depth 8 "ppm:$ENTRY"
    echo "Unlocking LUKS on installed QEMU VM..."
    sudo env OHIO_PLYMOUTH_WATERMARK="$WATERMARK" OHIO_PLYMOUTH_ENTRY="$ENTRY" LUKS_PROMPT_WAIT="${LUKS_PROMPT_WAIT:-0}" python3 "{{target}}/src/luks-unlock.py" qemu \
        "{{luks-qemu-monitor-installed}}" \
        "$PASSPHRASE" \
        "{{luks-qemu-serial-installed}}"
    # The installed system booted with `splash`, and the passphrase prompt was
    # Plymouth's graphical splash with Ohio's watermark (docs/branding.md).
    sudo python3 "{{target}}/src/luks-unlock.py" splash-check \
        /tmp/luks-screenshot-plymouth.ppm "{{luks-qemu-serial-installed}}" "$WATERMARK"

    # Show key screenshots inline for terminals that support it (Kitty, iTerm2)
    bash "{{target}}/src/show-screenshot.sh" /tmp/luks-screenshot-plymouth.ppm "Plymouth prompt" || true
    bash "{{target}}/src/show-screenshot.sh" /tmp/luks-screenshot-final.ppm "Final boot" || true

# ── Plain (no-encryption) install e2e ──────────────────────────────────────
# This is the install path most users actually run and (until this) had zero
# e2e coverage. Reuses luks-boot-qemu-live/-installed (booting is identical
# either way) with its own disk/monitor/serial variables so a plain and LUKS
# run can coexist without colliding.
#
# Local equivalent:
#   just debug=1 iso-sd-boot ohio
#   just plain-test-qemu ohio

plain-qemu-monitor-live := "/tmp/ohio-qemu-plain-live.sock"
plain-qemu-monitor-installed := "/tmp/ohio-qemu-plain-installed.sock"
plain-qemu-serial-live := "/tmp/ohio-qemu-plain-live-serial.log"
plain-qemu-serial-installed := "/tmp/ohio-qemu-plain-installed-serial.log"
# The last frame luks-unlock.py's wait-live saw, root-owned.
initial-setup-snap := "/tmp/luks-live-boot-snap.ppm"

# Run the full plain install end-to-end test in QEMU (CI entry point).
# Builds nothing — expects the ISO to already exist in {{output_dir}}.
plain-test-qemu target installer_channel="stable":
    #!/usr/bin/bash
    set -euo pipefail
    DISK="/var/tmp/ohio-plain-install-{{target}}-{{installer_channel}}.qcow2"
    SCRATCH="/var/tmp/ohio-plain-scratch-{{target}}-{{installer_channel}}.img"
    just luks-qemu-disk="$DISK" luks-scratch-disk="$SCRATCH" \
         luks-qemu-monitor-live="{{plain-qemu-monitor-live}}" \
         luks-qemu-serial-live="{{plain-qemu-serial-live}}" \
         luks-boot-qemu-live {{target}}
    just luks-qemu-ssh-port={{luks-qemu-ssh-port}} \
         luks-qemu-monitor-live="{{plain-qemu-monitor-live}}" \
         plain-install-qemu {{target}}
    # The Initial Setup proof boots this install twice; -snapshot drops each
    # boot's writes, so the second one still has no user.
    if [[ "${INITIAL_SETUP_PROOF:-0}" == 1 ]]; then
        export OHIO_INSTALLED_QEMU_ARGS="-snapshot"
        # The live boot left its own frame there.
        sudo rm -f "{{initial-setup-snap}}"
        # The guest dumps its journal some time after GDM starts; do not
        # collect the serial log before that.
        wait_diag() {
            sudo test -s "{{plain-qemu-serial-installed}}" || return 0
            for _ in $(seq 1 36); do
                sudo grep -aq OHIO_INITIAL_SETUP_DIAG_END "{{plain-qemu-serial-installed}}" && return 0
                sleep 5
            done
            echo "no journal dump on the serial log" >&2
        }
        # A failed proof keeps the last frame and shows how far the boot got.
        proof_failed() {
            out="${INITIAL_SETUP_PROOF_OUT:-output/initial-setup}"
            if sudo test -f "{{initial-setup-snap}}"; then
                mkdir -p "$out"
                sudo cat "{{initial-setup-snap}}" | convert ppm:- "$out/last-screendump.png" || true
            fi
            wait_diag
            sudo tail -n 60 "{{plain-qemu-serial-installed}}" >&2 || true
            # The markers and the whole journal dump, which the tail cuts off.
            sudo grep -a 'OHIO_INITIAL_SETUP_' "{{plain-qemu-serial-installed}}" >&2 || true
            sudo grep -a -A20 'OHIO_INITIAL_SETUP_FAIL' "{{plain-qemu-serial-installed}}" >&2 || true
            sudo sed -n '/OHIO_INITIAL_SETUP_DIAG_BEGIN/,/OHIO_INITIAL_SETUP_DIAG_END/p' \
                "{{plain-qemu-serial-installed}}" >&2 || true
        }
        trap '[[ $? == 0 ]] || proof_failed' EXIT
    fi
    # The desktop proof hovers the dock (scripts/show-apps-evidence.sh): an
    # absolute pointer, and a QMP socket to move it. So does the Initial Setup
    # walk, to press a keyring prompt's Cancel (scripts/keyring-prompt.sh).
    if [[ "${DESKTOP_PROOF:-0}" == 1 || "${INITIAL_SETUP_PROOF:-0}" == 1 ]]; then
        export OHIO_INSTALLED_QEMU_ARGS="${OHIO_INSTALLED_QEMU_ARGS:-} -device qemu-xhci -device usb-tablet -qmp unix:{{plain-qemu-monitor-installed}}.qmp,server,nowait"
    fi
    just luks-qemu-disk="$DISK" luks-scratch-disk="$SCRATCH" \
         luks-qemu-monitor-installed="{{plain-qemu-monitor-installed}}" \
         luks-qemu-serial-installed="{{plain-qemu-serial-installed}}" \
         luks-boot-qemu-installed {{target}}
    just plain-qemu-monitor-installed="{{plain-qemu-monitor-installed}}" \
         plain-qemu-serial-installed="{{plain-qemu-serial-installed}}" \
         plain-wait-boot {{target}}
    # DESKTOP_PROOF=1: the install turned on autologin and sshd; prove a
    # terminal on the Tuna desktop runs fastfetch (after projectbluefin/utah).
    # Not with TUNA_SETUP_PROOF: Tuna Setup and the welcome cover the terminal.
    if [[ "${DESKTOP_PROOF:-0}" == 1 && "${TUNA_SETUP_PROOF:-0}" != 1 ]]; then
        # What iso-sd-boot put on the ISO, for the Show Apps evidence.
        OHIO_PAYLOAD_REF_FILE="{{output_dir}}/{{target}}-payload-ref" \
        ./scripts/desktop-fastfetch-proof.sh {{installed-ssh-port}} \
            "{{plain-qemu-monitor-installed}}" ohiotest ohiotest \
            "${DESKTOP_PROOF_OUT:-output/desktop-fastfetch.png}" \
            "/tmp/plain-screenshot-final.ppm"
    fi
    # INITIAL_SETUP_PROOF=1: the install has no user, so the unit from
    # scripts/initial-setup-proof-prepare.sh prints a serial marker once
    # gnome-initial-setup runs under GDM. Then screenshot every page at
    # 1280x800, at the default text size and, after a second boot, with Large
    # Text (scripts/initial-setup-walk.sh).
    if [[ "${INITIAL_SETUP_PROOF:-0}" == 1 ]]; then
        LOG="{{plain-qemu-serial-installed}}"
        OUT="${INITIAL_SETUP_PROOF_OUT:-output/initial-setup}"
        failed=0
        for size in default:1.0 large-text:1.25; do
            name=${size%:*}
            if [[ "$name" == large-text ]]; then
                # This boot's dump is lost once it quits.
                [[ "$failed" == 0 ]] || wait_diag
                sudo cp "$LOG" "${LOG%.log}-default.log"
                echo quit | sudo socat - "UNIX-CONNECT:{{plain-qemu-monitor-installed}}" >/dev/null
                # QEMU under sudo left these root-owned in /tmp.
                sudo rm -f "$LOG" "{{plain-qemu-monitor-installed}}" \
                    "{{plain-qemu-monitor-installed}}.qmp"
                OHIO_INSTALLED_QEMU_ARGS="$OHIO_INSTALLED_QEMU_ARGS -smbios type=1,serial=ohio-large-text" \
                    just luks-qemu-disk="$DISK" luks-scratch-disk="$SCRATCH" \
                         luks-qemu-monitor-installed="{{plain-qemu-monitor-installed}}" \
                         luks-qemu-serial-installed="$LOG" \
                         luks-boot-qemu-installed {{target}}
                just plain-qemu-monitor-installed="{{plain-qemu-monitor-installed}}" \
                     plain-qemu-serial-installed="$LOG" \
                     plain-wait-boot {{target}}
            fi
            for _ in $(seq 1 120); do
                sudo grep -qE 'OHIO_INITIAL_SETUP_(OK|FAIL)' "$LOG" 2>/dev/null && break
                sleep 5
            done
            sudo grep -a -A20 -E 'OHIO_INITIAL_SETUP_(TEXT_SCALE|OK|FAIL)' "$LOG" || true
            sudo grep -aq OHIO_INITIAL_SETUP_OK "$LOG"
            if ! sudo grep -aq "OHIO_INITIAL_SETUP_TEXT_SCALE=${size#*:}" "$LOG"; then
                echo "FAIL: $name: Initial Setup does not read text-scaling-factor ${size#*:}" >&2
                failed=1
            fi
            ./scripts/initial-setup-walk.sh "{{plain-qemu-monitor-installed}}" "$OUT" "$name" || failed=1
        done
        [[ "$failed" == 0 ]]
    fi
    # TUNA_SETUP_PROOF=1 (with DESKTOP_PROOF=1): the autologin user's first
    # login runs tuna-setup; scripts/tuna-setup-proof-prepare.sh prints the marker.
    if [[ "${TUNA_SETUP_PROOF:-0}" == 1 ]]; then
        LOG="{{plain-qemu-serial-installed}}"
        for _ in $(seq 1 120); do
            sudo grep -qE 'OHIO_TUNA_SETUP_(OK|FAIL)' "$LOG" 2>/dev/null && break
            sleep 5
        done
        sudo grep -a -A20 -E 'OHIO_TUNA_SETUP_(OK|FAIL)' "$LOG" || true
        sudo grep -aq OHIO_TUNA_SETUP_OK "$LOG"
        ./scripts/first-login-proof.sh {{installed-ssh-port}} "{{plain-qemu-monitor-installed}}" \
            ohiotest ohiotest "${TUNA_SETUP_PROOF_OUT:-output/first-login}"
    fi

# Speech proof on the installed system that plain-test-qemu left running
# with DESKTOP_PROOF=1 (scripts/spiel-tts-proof.sh): Spiel and both
# providers, Orca on Spiel (key echo, Say All by marks), and Speech
# Dispatcher through Spiel. The installed VM has a sound card with a null
# backend, so the session has a real sink to capture.
plain-speech-proof target:
    ./scripts/spiel-tts-proof.sh {{installed-ssh-port}} ohiotest ohiotest "{{output_dir}}/speech"

# Advisory dictation proof (#715) on the same running system: Hex installed on
# first boot, its model downloaded, and F9 typing what a virtual microphone
# hears into a text field (scripts/dictation-proof.sh).
plain-dictation-proof target:
    ./scripts/dictation-proof.sh {{installed-ssh-port}} \
        "{{plain-qemu-monitor-installed}}" ohiotest ohiotest \
        "{{output_dir}}/dictation"

# Run fisherman plain (no-encryption) install via SSH into the live QEMU VM.
plain-install-qemu target:
    ./scripts/plain-install-qemu.sh "{{target}}" "{{luks-qemu-ssh-port}}" "{{luks-qemu-monitor-live}}"

# Require an installed-OS boot signal and a stable GUI, with no passphrase.
plain-wait-boot target:
    #!/usr/bin/bash
    set -euo pipefail
    sudo python3 "{{target}}/src/luks-unlock.py" wait-boot \
        "{{plain-qemu-monitor-installed}}" "/tmp/plain-screenshot-final.ppm" \
        "{{plain-qemu-serial-installed}}"
    bash "{{target}}/src/show-screenshot.sh" /tmp/plain-screenshot-final.ppm "Installed boot (plain)" || true

# System proof on the installed system that plain-test-qemu left running
# with DESKTOP_PROOF=1 (scripts/system-proof.sh): LocalSearch activation,
# GeoClue's Tuna agent, NetworkManager's plugins, the initramfs's microcode,
# mei_gsc_proxy and regulatory.db, pam_oo7's logging and the default fonts.
plain-system-proof target:
    ./scripts/system-proof.sh {{installed-ssh-port}} ohiotest ohiotest "{{output_dir}}/system-proof.log"

# Opt-in userdb proof (#306) on the same running system: a userdb-only user
# in tuna-auth's UID range, served from a static /run/userdb drop-in, through
# nss-systemd and accounts-daemon (scripts/userdb-proof.sh).
plain-userdb-proof target:
    ./scripts/userdb-proof.sh {{installed-ssh-port}} ohiotest ohiotest "{{output_dir}}/userdb-proof.log"

# Session restore proof on the same running system: with "reopen apps" on,
# an app and its text come back after a logout, and after a restart
# (scripts/session-restore-proof.sh). It signs in at the greeter through the
# QEMU monitor and reboots the VM; automatic login stays on.
plain-session-restore-proof target:
    ./scripts/session-restore-proof.sh {{installed-ssh-port}} \
        "{{plain-qemu-monitor-installed}}" ohiotest ohiotest \
        "{{output_dir}}/session-restore-proof.log"

# Password login proof (#152) on the same running system: turn automatic
# login off, reboot, sign in at the greeter through the QEMU monitor, and
# require Plymouth released and Power Profiles up, then log out and require
# the greeter back (scripts/password-login-proof.sh). It reboots the VM, so run it last.
plain-password-login-proof target:
    ./scripts/password-login-proof.sh {{installed-ssh-port}} \
        "{{plain-qemu-monitor-installed}}" ohiotest ohiotest \
        "{{output_dir}}/password-login"
