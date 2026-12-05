#!/usr/bin/bash
# Pre-install flatpaks into the live squashfs (ported from tuna-os/tromso).
#
# Uses --mount=type=cache,target=/var/cache/flatpak-dl to persist the flatpak
# ostree repo across builds. On each run the script:
#   1. Seeds /var/lib/flatpak/repo from the build cache (warm start)
#   2. Installs the installer frontend from /installer-repo (the ostree repo
#      the Containerfile's installer-flatpak stage imported from the pinned
#      OCI bundle) and reconciles the Flathub apps to /tmp/flatpaks-list
#      (only deltas downloaded)
#   3. Saves the repo back to the cache for next build
#
# The installer goes into the ISO only: Ohio's OS image never ships it.
# Requires network at build time; CAP_SYS_ADMIN for dbus.

set -exo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# One file names the frontend for this script and configure-live.sh: when the
# two disagreed in tromso, the installer never launched.
INSTALLER_APP_ID=$(tr -d '[:space:]' < "${SCRIPT_DIR}/installer-app-id")
[[ "$INSTALLER_APP_ID" =~ ^[A-Za-z0-9_.-]+$ ]]

FLATPAK_CACHE="/var/cache/flatpak-dl"

mkdir -p "${FLATPAK_CACHE}/tmp"
export TMPDIR="${FLATPAK_CACHE}/tmp"
mkdir -p /run/dbus
# flatpak's OCI token fetch opens /var/tmp, which the build container lacks
# ("Failed to get tokens for ref: opendir(/var/tmp)").
mkdir -p "$(readlink -f /var/tmp)"
chmod 1777 "$(readlink -f /var/tmp)"

# The system dbus-daemon refuses to start without a valid machine-id.
if [ ! -s /etc/machine-id ]; then
    systemd-machine-id-setup || dbus-uuidgen --ensure=/etc/machine-id
fi

dbus-daemon --system --fork --nopidfile
sleep 1

if [ -d "${FLATPAK_CACHE}/repo/refs" ]; then
    echo "Seeding flatpak repo from build cache..."
    # cp, not rsync: GNOME OS images are not known to ship rsync.
    mkdir -p /var/lib/flatpak/repo
    cp -an "${FLATPAK_CACHE}/repo/." /var/lib/flatpak/repo/ || true
    echo "Cache seed complete"
fi

flatpak remote-add --system --if-not-exists flathub \
    https://dl.flathub.org/repo/flathub.flatpakrepo

# The GNOME frontend (tuna-os/installer), built into the ISO from the
# digest-pinned OCI bundle (Containerfile, stage installer-flatpak). The
# tuna-os Flatpak remote is not used; a build cache seeded before this change
# may still name it, so it is deleted. The local remote exists only for this
# install and is deleted after it, so the live system and the target carry no
# remote pointing at the build.
# INSTALLER_CHANNEL is accepted for CLI compatibility; the pin is the channel.
flatpak remote-delete --system --force tuna-os 2>/dev/null || true
flatpak remote-add --system --if-not-exists --no-gpg-verify ohio-installer-local \
    file:///installer-repo
flatpak install --system --noninteractive --reinstall --no-related \
    ohio-installer-local "${INSTALLER_APP_ID}"
flatpak remote-delete --system --force ohio-installer-local
flatpak info --system "${INSTALLER_APP_ID}" >/dev/null

flatpak override --system --filesystem=/etc:ro "${INSTALLER_APP_ID}"

readarray -t WANTED < <(grep -v '^[[:space:]]*#' /tmp/flatpaks-list | grep -v '^[[:space:]]*$')

if [ "${#WANTED[@]}" -gt 0 ]; then
    flatpak install --system --noninteractive --no-related --or-update flathub "${WANTED[@]}"
fi

readarray -t INSTALLED < <(flatpak list --app --system --columns=application 2>/dev/null || true)
for app in "${INSTALLED[@]}"; do
    [[ "$app" == "$INSTALLER_APP_ID" ]] && continue
    wanted=false
    for want in "${WANTED[@]}"; do [[ "$want" == "$app" ]] && wanted=true; done
    if [[ "$wanted" == false ]]; then
        echo "Removing dropped flatpak: $app"
        flatpak uninstall --system --noninteractive "$app" || true
    fi
done

flatpak uninstall --system --noninteractive --unused || true

echo "Saving flatpak repo to build cache..."
rm -rf "${FLATPAK_CACHE}/repo"
mkdir -p "${FLATPAK_CACHE}"
cp -a /var/lib/flatpak/repo "${FLATPAK_CACHE}/repo"
echo "Cache updated"
