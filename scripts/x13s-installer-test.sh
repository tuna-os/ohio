#!/usr/bin/env bash
# Boot the X13s installer ISO as a USB stick in an arm64 VM, check that the live
# session logs in without Initial Setup or a keyring daemon (#578), install it
# to a blank encrypted disk with the fisherman on the ISO, then boot that disk.
# The ISO is not changed: the test's steps and the disk's passphrase reach the
# guest as systemd credentials in SMBIOS.
# A VM is not an X13s; this proves the medium and the install, not the laptop.
#
# Usage: scripts/x13s-installer-test.sh <iso> <log-dir>
set -euo pipefail

iso=$(realpath "${1:?usage: $0 <iso> <log-dir>}")
logs=$(realpath -m "${2:?usage: $0 <iso> <log-dir>}")
mkdir -p "$logs"
firmware=${AAVMF_DIR:-/usr/share/AAVMF}
# Test only: it protects a disk that is deleted when this script ends.
luks_passphrase=ohio-x13s-test
work=$(mktemp -d -p "${TMPDIR:-/var/tmp}")
trap 'sudo rm -rf "$work"' EXIT

qemu-img create -q -f qcow2 "$work/target.qcow2" 64G
qemu-img create -q -f raw "$work/scratch.img" 24G

# Not "-cpu max": edk2 2025.11 hangs on it under TCG before it loads anything.
accel=(-accel "tcg,thread=multi" -cpu neoverse-n1)
if [ -e /dev/kvm ] && sudo test -w /dev/kvm; then accel=(-accel kvm -cpu host); fi

# credentials <script>: QEMU arguments that run the script once the guest is up.
credentials() {
    local after=$1 script=$2 unit dropin
    unit=$(printf '%s\n' '[Unit]' "After=$after" "Requires=$after" '[Service]' \
        'Type=oneshot' 'ImportCredential=x13s.script' 'TimeoutStartSec=infinity' \
        'ExecStart=/bin/bash ${CREDENTIALS_DIRECTORY}/x13s.script' \
        'StandardOutput=journal' 'StandardError=journal' | base64 -w0)
    dropin=$(printf '%s\n' '[Unit]' 'Wants=x13s-test.service' | base64 -w0)
    printf '%s\n' \
        -smbios "type=11,value=io.systemd.credential.binary:systemd.extra-unit.x13s-test.service=$unit" \
        -smbios "type=11,value=io.systemd.credential.binary:systemd.unit-dropin.multi-user.target=$dropin" \
        -smbios "type=11,value=io.systemd.credential.binary:x13s.script=$(base64 -w0 <"$script")"
}

# The serial getty hangs up ttyAMA0, which kills any descriptor already open on
# it. So the guest scripts reopen the port for every line.
serial='exec > >(while IFS= read -r line; do printf "%s\\n" "$line" >/dev/ttyAMA0; done) 2>&1'

# boot <log> <success-marker> <seconds> <qemu args...>
boot() {
    local log=$1 marker=$2 seconds=$3
    shift 3
    cp "$firmware/AAVMF_VARS.fd" "$work/vars.fd"
    : >"$log"
    sudo timeout "$seconds" qemu-system-aarch64 -machine virt "${accel[@]}" -smp 4 -m 10G \
        -drive if=pflash,format=raw,readonly=on,file="$firmware"/AAVMF_CODE.fd \
        -drive "if=pflash,format=raw,file=$work/vars.fd" \
        -device virtio-gpu-pci -display none -nic none -no-reboot \
        -serial "file:$log" "$@" &
    local pid=$! minutes=0
    while sudo kill -0 "$pid" 2>/dev/null; do
        sleep 60
        echo "--- $(date -u +%T) ${log##*/}"
        sudo tail -n 3 "$log" || true
        if grep -aq "^X13S_TEST_FAILED" "$log"; then break; fi
        minutes=$((minutes + 1))
        if [ "$minutes" -eq 10 ] && ! grep -aq 'BdsDxe: starting' "$log"; then
            echo "::error::the firmware started no boot entry in 10 minutes"
            sudo pkill -f "file:$log" || true
            break
        fi
    done
    wait "$pid" || true
    if ! grep -q "$marker" "$log"; then
        echo "::error::$marker not found in ${log##*/}"
        sudo tail -n 150 "$log"
        exit 1
    fi
}

echo "$serial" >"$work/install.sh"
echo "passphrase=$luks_passphrase" >>"$work/install.sh"
cat >>"$work/install.sh" <<'GUEST'
set -euxo pipefail
trap 'echo X13S_TEST_FAILED; sleep 10; systemctl poweroff' ERR

# The live session, before the install. The compositor starts tuna-session.target
# (which pulls in graphical-session.target) once it is up; the greeter does not.
user_systemctl() {
    # sudo, not runuser: the image has no runuser.
    sudo -u liveuser env XDG_RUNTIME_DIR="/run/user/$(id -u liveuser)" systemctl --user "$@"
}
session_up() {
    user_systemctl is-active graphical-session.target &&
        user_systemctl is-active tuna-session.target
}
live_home=
observe() {
    echo "--- live session ---"
    for unit in graphical-session.target tuna-session.target; do
        echo "$unit: $(user_systemctl is-active "$unit" 2>&1)"
    done
    loginctl list-sessions --no-pager || true
    ps -u liveuser -ww -o pid=,args= || true
    echo "passwd home: $live_home"
    ls -la "$live_home/.config" || true
}
live_fail() {
    observe
    echo "live session: $*"
    echo X13S_TEST_FAILED
    sleep 10
    systemctl poweroff
    exit 1
}
# Up to 30 minutes of waiting: the VM may run under TCG.
tries=0
until session_up; do
    tries=$((tries + 1))
    if [ "$tries" -ge 180 ]; then live_fail "liveuser's Tuna session did not start"; fi
    sleep 10
done
# Time for whatever starts at login to show up.
sleep 300
if ! session_up; then live_fail "liveuser's Tuna session did not stay up"; fi
live_home=$(getent passwd liveuser | cut -d: -f6) || live_fail "liveuser has no passwd entry"
procs=$(ps -u liveuser -ww -o pid=,args=) || live_fail "cannot list liveuser's processes"
if grep -E 'gnome-initial-setup|tuna-initial-setup|tuna-setup|oo7-daemon|gnome-keyring-daemon|prompter' <<<"$procs"; then
    live_fail "Initial Setup or a keyring process is running"
fi
for stamp in gnome-initial-setup-done gnome-initial-setup-online-accounts-done; do
    if [ ! -f "$live_home/.config/$stamp" ]; then live_fail "$live_home/.config/$stamp is missing"; fi
done
observe
echo X13S_LIVE_SESSION_OK

# Show that the install is still moving: sectors written to the target disk.
(set +x; while sleep 300; do echo "installing: $(awk '{print $7}' /sys/block/vda/stat) sectors written"; done) &
mkfs.ext4 -qF /dev/vdb
umount /var/tmp || true
mount /dev/vdb /var/tmp
media=/etc/bootc-installer/media-input.json
jq -n --arg image "$(jq -er .image $media)" --arg target "$(jq -er .targetImgref $media)" \
    --arg passphrase "$passphrase" \
    '{disk: "/dev/vda", filesystem: "btrfs", image: $image, targetImgref: $target,
      composeFsBackend: true, bootloader: "systemd", hostname: "ohio-x13s-test",
      encryption: {type: "luks-passphrase", passphrase: $passphrase}, flatpaks: [],
      user: {username: "ohiotest", fullname: "Ohio Test", password: "ohiotest", groups: []}}' \
    >/tmp/recipe.json
/usr/local/bin/fisherman /tmp/recipe.json
echo X13S_INSTALL_OK
sleep 10
systemctl poweroff
GUEST

echo "$serial" >"$work/booted.sh"
cat >>"$work/booted.sh" <<'GUEST'
set -uxo pipefail
sleep 60
bootc status
cat /proc/cmdline
lsblk
# / is the composefs overlay; the disk's filesystem is mounted on /sysroot.
root_device=$(findmnt -nvo SOURCE --target /sysroot)
if systemctl is-active display-manager.service &&
    grep -q arm64.nopauth /proc/cmdline &&
    grep -qwF systemd.tpm2_wait=0 /proc/cmdline &&
    [ "$(lsblk -ndo TYPE "$root_device")" = crypt ]; then
    echo X13S_BOOT_OK
else
    systemctl --failed
    echo X13S_TEST_FAILED
fi
sleep 10
systemctl poweroff
GUEST

cp "$iso" "$work/stick.img"
mapfile -t creds < <(credentials live-ready.service "$work/install.sh")
boot "$logs/install.log" X13S_INSTALL_OK 14400 \
    -device qemu-xhci \
    -drive "if=none,id=stick,format=raw,file=$work/stick.img" \
    -device usb-storage,drive=stick,bootindex=0 \
    -drive "if=none,id=target,format=qcow2,file=$work/target.qcow2" \
    -device virtio-blk-pci,drive=target \
    -drive "if=none,id=scratch,format=raw,cache=unsafe,file=$work/scratch.img" \
    -device virtio-blk-pci,drive=scratch \
    "${creds[@]}"
# Anchored: the guest's trace of its own echo must not count.
if ! grep -aq '^X13S_LIVE_SESSION_OK' "$logs/install.log"; then
    echo "::error::X13S_LIVE_SESSION_OK not found in install.log"
    exit 1
fi

mapfile -t creds < <(credentials display-manager.service "$work/booted.sh")
# Unlock the disk unattended. The initrd's generated systemd-cryptsetup@ units
# import cryptsetup.* credentials, and systemd-cryptsetup reads
# cryptsetup.passphrase before it asks (systemd 256 or later):
# https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptsetup.html#Credentials
# https://systemd.io/CREDENTIALS/ (SMBIOS credentials are there in the initrd)
# So this does not show that the passphrase prompt appears. QEMU here has no
# TPM either, so it cannot reproduce the 90 second wait of #629.
creds+=(-smbios "type=11,value=io.systemd.credential.binary:cryptsetup.passphrase=$(printf %s "$luks_passphrase" | base64 -w0)")
boot "$logs/installed.log" X13S_BOOT_OK 3600 \
    -drive "if=none,id=target,format=qcow2,file=$work/target.qcow2" \
    -device virtio-blk-pci,drive=target,bootindex=0 \
    "${creds[@]}"
echo "The installer ISO booted from USB, installed, and the installed disk reached the login screen."
