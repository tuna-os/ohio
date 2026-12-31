#!/usr/bin/bash
# Live-environment setup for the Ohio ISO (ported from tuna-os/tromso's
# tromso/src/configure-live.sh, with Dakota's live-session unit masks).
#
# Runs inside the final Ohio container stage with:
#   --cap-add sys_admin --security-opt label=disable
#
# At this point the initramfs has already been replaced (by the Debian
# initramfs-builder stage) with a dmsquash-live one. This script sets up the
# runtime live session: the live user, GDM autologin into the Tuna session,
# the installer and its autostart, fisherman on the host path, polkit, and the
# OHIO_LIVE_READY serial marker.
#
# Everything here is live-only: fisherman installs the untouched payload at
# /usr/lib/tunaos/payload (scripts/embed-oci-payload.sh), never this root.

set -exo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Branding ──────────────────────────────────────────────────────────────────
# The live strings come from the brand rendered from tunaos.toml and checked in
# under files/branding/generated (the Containerfile copies branding.env next to
# this script), not from the payload: the payload can predate the branding.
BRANDING_ENV="${SCRIPT_DIR}/branding.env"
[[ -f "$BRANDING_ENV" ]] || { echo "ERROR: ${BRANDING_ENV} missing (build with --build-context branding=files/branding/generated)" >&2; exit 1; }
# shellcheck source=/dev/null
. "$BRANDING_ENV"

# Fill the @SIBLING_*@ and @TUNAOS_PROJECT_NAME@ tokens of an installer file.
render_branding() {
    sed -e "s|@SIBLING_NAME@|${SIBLING_NAME}|g" \
        -e "s|@SIBLING_DESCRIPTION@|${SIBLING_DESCRIPTION}|g" \
        -e "s|@SIBLING_BASE@|${SIBLING_BASE}|g" \
        -e "s|@SIBLING_HOME_URL@|${SIBLING_HOME_URL}|g" \
        -e "s|@SIBLING_BUG_REPORT_URL@|${SIBLING_BUG_REPORT_URL}|g" \
        -e "s|@SIBLING_DEFAULT_HOSTNAME@|${SIBLING_DEFAULT_HOSTNAME}|g" \
        -e "s|@TUNAOS_PROJECT_NAME@|${TUNAOS_PROJECT_NAME}|g" "$1" > "$2"
    if grep -q '@[A-Z_]*@' "$2"; then
        echo "ERROR: unrendered branding token in $2" >&2
        exit 1
    fi
}
INSTALLER_APP_ID=$(tr -d '[:space:]' < "${SCRIPT_DIR}/installer-app-id")
[[ "$INSTALLER_APP_ID" =~ ^[A-Za-z0-9_.-]+$ ]]
LIVE_USER=liveuser

# ── Live user ─────────────────────────────────────────────────────────────────
# Ohio's home.mount binds /var/home over /home at boot, which hides anything the
# build writes under /home; pam_mkhomedir then makes an empty home at login, and
# the stamps and unit masks below are gone (#523). So make the home under
# /var/home and record the /home path the booted system sees.
mkdir -p /var/home
useradd --create-home --home-dir "/var/home/${LIVE_USER}" --uid 1000 --user-group \
    --comment "Live User" "$LIVE_USER" || true
usermod --home "/home/${LIVE_USER}" "$LIVE_USER"
id "$LIVE_USER"
passwd --delete "$LIVE_USER"

# Access to DRM devices for the compositor.
usermod -aG video,render "$LIVE_USER" || usermod -aG video "$LIVE_USER"

# Restore setuid on sudo: an export can drop special permission bits
# (sudo-rs is installed 4755 by elements/bluefin/sudo-rs.bst).
chmod u+s /usr/bin/sudo

# Passwordless sudo: the install tests run `sudo fisherman` over SSH.
mkdir -p /etc/sudoers.d
echo "${LIVE_USER} ALL=(ALL) NOPASSWD: ALL" > "/etc/sudoers.d/${LIVE_USER}"
chmod 0440 "/etc/sudoers.d/${LIVE_USER}"

# Debug builds only (the install tests): SSH into the live session.
if [[ "${DEBUG:-0}" == "1" ]]; then
    SSHD_UNIT=""
    for unit in sshd.service ssh.service; do
        if [[ -f "/usr/lib/systemd/system/${unit}" ]]; then SSHD_UNIT="$unit"; break; fi
    done
    # Fail the build, not the test an hour later: debug media without sshd
    # cannot be driven at all.
    [[ -n "$SSHD_UNIT" ]] || { echo "ERROR: debug=1 needs sshd, and the image has no sshd unit" >&2; exit 1; }

    echo "${LIVE_USER}:live" | chpasswd
    passwd --unlock root
    echo "root:root" | chpasswd

    mkdir -p /etc/systemd/system/multi-user.target.wants
    ln -sf "/usr/lib/systemd/system/${SSHD_UNIT}" \
        "/etc/systemd/system/multi-user.target.wants/${SSHD_UNIT}"

    mkdir -p /etc/ssh/sshd_config.d
    cat > /etc/ssh/sshd_config.d/90-live-debug.conf << 'SSHEOF'
PermitEmptyPasswords no
PasswordAuthentication yes
KbdInteractiveAuthentication yes
PermitRootLogin yes
SSHEOF
    # Host keys baked into the image: acceptable only because debug media is
    # built for CI and never published.
    ssh-keygen -A

    if [[ -d /usr/lib/firewalld ]]; then
        mkdir -p /etc/firewalld/zones
        cat > /etc/firewalld/zones/public.xml << 'FWEOF'
<?xml version="1.0" encoding="utf-8"?>
<zone>
  <short>Public</short>
  <service name="ssh"/>
  <service name="mdns"/>
  <service name="dhcpv6-client"/>
</zone>
FWEOF
    fi
fi

# ── Units that must not run in the live session ──────────────────────────────
# Dakota's list (files/live-iso/build.py, LIVE_MASKS): updaters, first-boot
# jobs and everything that writes to the ESP or a swap file. The medium is
# read-only and a failing /boot automount takes down every service sandboxed
# against it. Masking a unit the image lacks is harmless.
systemctl mask \
    bluefin-swapfile-init.service var-swap-swapfile.swap \
    flatpak-preinstall.service dakota-secure-boot-update.service \
    bluefin-remove-installer.service ublue-booted-image.service \
    tuna-update.timer bootc-fetch-apply-updates.timer boot.automount \
    efi.automount systemd-boot-random-seed.service \
    systemd-boot-update.service \
    sleep.target suspend.target hibernate.target hybrid-sleep.target

# ── GDM autologin into the Tuna session ──────────────────────────────────────
# Ohio's custom.conf (files/tuna/custom.conf) makes Tuna the FallbackSession;
# keep that and add autologin. Initial setup is off: the live user exists.
mkdir -p /etc/gdm
cat > /etc/gdm/custom.conf << GDMEOF
# Ohio live session (ohio/src/configure-live.sh)
[daemon]
FallbackSession=tuna
AutomaticLoginEnable=True
AutomaticLogin=${LIVE_USER}
InitialSetupEnable=False
GDMEOF

# Name the session explicitly too, so autologin never depends on the fallback.
mkdir -p /var/lib/AccountsService/users
cat > "/var/lib/AccountsService/users/${LIVE_USER}" << ASEOF
[User]
Session=tuna
SystemAccount=false
ASEOF
chmod 0600 "/var/lib/AccountsService/users/${LIVE_USER}"

# GNOME Initial Setup's per-user first-login run (including Ohio's AI
# Assistant and Online Accounts pages) is not wanted in the live session.
LIVE_HOME="/var/home/${LIVE_USER}"
install -d -o "$LIVE_USER" -g "$LIVE_USER" "${LIVE_HOME}/.config"
for stamp in gnome-initial-setup-done \
             gnome-initial-setup-ai-assistant-done \
             gnome-initial-setup-online-accounts-done; do
    install -o "$LIVE_USER" -g "$LIVE_USER" -m 0644 /dev/null "${LIVE_HOME}/.config/${stamp}"
    printf 'yes\n' > "${LIVE_HOME}/.config/${stamp}"
done

# The live user has no password, so no Secret Service or keyring daemon may run
# and prompt to unlock a keyring (matching elements/iso/installer.bst).
install -d -o "$LIVE_USER" -g "$LIVE_USER" \
    "${LIVE_HOME}/.config/systemd" "${LIVE_HOME}/.config/systemd/user"
for unit in oo7-daemon.service oo7-portal.service gnome-keyring-daemon.service \
            gnome-keyring-daemon.socket dbus-org.freedesktop.secrets.service; do
    ln -sf /dev/null "${LIVE_HOME}/.config/systemd/user/${unit}"
    chown -h "${LIVE_USER}:${LIVE_USER}" "${LIVE_HOME}/.config/systemd/user/${unit}"
done

# ── No lock screen, blanking or sleep in the live session ────────────────────
# Ohio reads the `distro` system database (elements/bluefin/common.bst writes
# /etc/dconf/profile/user); a missing dconf is a build error here, since the
# defaults would silently not apply.
mkdir -p /etc/dconf/db/distro.d
cat > /etc/dconf/db/distro.d/99-ohio-live << 'DCONFEOF'
[org/gnome/desktop/session]
idle-delay=uint32 0

[org/gnome/desktop/screensaver]
lock-enabled=false

[org/gnome/settings-daemon/plugins/power]
sleep-inactive-ac-type='nothing'
sleep-inactive-battery-type='nothing'
sleep-inactive-ac-timeout=0
sleep-inactive-battery-timeout=0

# Start on the desktop, so the installer has keyboard focus (#523). In the
# startup overview the Search entry has it and the installer is a preview.
# Live session only: installed systems keep the overview at login.
[org/gnome/shell/extensions/dash-to-dock]
disable-overview-on-startup=true
DCONFEOF
grep -q 'system-db:distro' /etc/dconf/profile/user
dconf update

# ── /var/tmp tmpfs ────────────────────────────────────────────────────────────
cat > /usr/lib/systemd/system/var-tmp.mount << 'UNITEOF'
[Unit]
Description=Large tmpfs for /var/tmp in the live environment

[Mount]
What=tmpfs
Where=/var/tmp
Type=tmpfs
Options=size=8G,nr_inodes=1m

[Install]
WantedBy=local-fs.target
UNITEOF
systemctl enable var-tmp.mount

# The writable live overlay hides the squashfs ST_RDONLY flag. Bind the OCI
# layout read-only so fisherman's immutable-media preflight sees a real
# read-only mount, not just root-owned files on an overlay.
mkdir -p /usr/lib/tunaos/payload
cat > /usr/lib/systemd/system/usr-lib-tunaos-payload.mount << 'UNITEOF'
[Unit]
Description=Immutable offline OCI payload
Before=display-manager.service live-ready.service

[Mount]
What=/usr/lib/tunaos/payload
Where=/usr/lib/tunaos/payload
Type=none
Options=bind,ro

[Install]
RequiredBy=local-fs.target
UNITEOF
systemctl enable usr-lib-tunaos-payload.mount

# ── Live-ready marker service ─────────────────────────────────────────────────
# Prints OHIO_LIVE_READY to the serial console once GDM (display-manager.service)
# has started and the payload is mounted. The ISO boot gate and the install
# tests grep the serial log for this token; it is not proof of a rendered
# desktop, which luks-unlock.py wait-live checks separately.
cat > /usr/lib/systemd/system/live-ready.service << 'LREOF'
[Unit]
Description=Live environment ready marker
After=display-manager.service usr-lib-tunaos-payload.mount
Requires=display-manager.service usr-lib-tunaos-payload.mount

[Service]
Type=oneshot
ExecStart=/bin/echo OHIO_LIVE_READY
StandardOutput=tty
TTYPath=/dev/ttyS0

[Install]
WantedBy=multi-user.target
LREOF
# arm64 has no ttyS0: the marker goes to whichever console the kernel chose.
if [[ "$(uname -m)" == aarch64 ]]; then
    sed -i 's|^TTYPath=.*|TTYPath=/dev/console|' /usr/lib/systemd/system/live-ready.service
fi
systemctl enable live-ready.service

# fisherman creates /var/fisherman-tmp
mkdir -p /var/fisherman-tmp

# ── Installer configuration ───────────────────────────────────────────────────
# The frontend reads these from /run/host/etc inside its sandbox.
# embed-oci-payload.sh rewrites imgref/default_image to the channel ref, and
# media-input.json names fisherman's offline payload.
#
# Workaround (tuna-os/fisherman#589): shipping /etc/bootc-installer/recipe.json
# gives the GUI its image reference. On rd.live.image media `bootc status` has
# no booted image and `fisherman probe` falls back to media-input.json only on
# tacklebox media, so live_image is empty; without this file the GUI matches no
# images.json entry, erases the disk as XFS without composefs and fails with
# "Commit object not found".
# Upstream: https://github.com/tuna-os/fisherman/pull/589
# Why it must go: /etc/bootc-installer/recipe.json is a full copy of the
# bundle's steps and shadows /app/share/bootc-installer/recipe.json inside the
# Flatpak, so any step the installer adds or renames is silently overridden;
# re-check recipe.json on every INSTALLER_OCI_DIGEST bump in ohio/Containerfile.
# Remove when: the pinned installer bundle carries a fisherman with #589 and a
# GUI install matches the images.json entry without this file.
mkdir -p /etc/bootc-installer /etc/tuna-installer
render_branding "$SCRIPT_DIR/etc/bootc-installer/images.json" /etc/bootc-installer/images.json
render_branding "$SCRIPT_DIR/etc/bootc-installer/branding.json" /etc/bootc-installer/branding.json
render_branding "$SCRIPT_DIR/etc/bootc-installer/recipe.json" /etc/bootc-installer/recipe.json
render_branding "$SCRIPT_DIR/etc/bootc-installer/images.json" /etc/tuna-installer/images.json
touch /etc/bootc-installer/live-iso-mode

# ── Installer autostart ───────────────────────────────────────────────────────
# Tuna Desktop starts tuna-session.target in a user session (tuna-desktop
# crates/compositor/src/session_services.rs) and does not run XDG autostart,
# so the installer is a user unit of that target. The greeter session queues
# no tuna-session.target, and ConditionUser keeps it to the live user.
cat > /usr/lib/systemd/user/ohio-live-installer.service << UNITEOF
[Unit]
Description=${SIBLING_INSTALLER_NAME} (live session)
ConditionUser=${LIVE_USER}
PartOf=tuna-session.target
After=tuna-session.target

[Service]
Type=simple
ExecStart=/usr/bin/flatpak run ${INSTALLER_APP_ID}
Restart=no

[Install]
WantedBy=tuna-session.target
UNITEOF
mkdir -p /usr/lib/systemd/user/tuna-session.target.wants
ln -sf ../ohio-live-installer.service \
    /usr/lib/systemd/user/tuna-session.target.wants/ohio-live-installer.service

# ── fisherman on the host path ────────────────────────────────────────────────
# Frontends escalate with `flatpak-spawn --host pkexec /usr/local/bin/fisherman`
# (INSTALLER-FRONTENDS.md §3); the install tests run it with sudo. The binary
# is the checksum-pinned fisherman release the Containerfile adds, because the
# GNOME frontend's bundled copy cannot install from media-input.json. A live
# ISO without fisherman cannot install, so its absence fails the build.
# /usr/local is a symlink to ../var/usrlocal on bootc layouts, and mkdir -p
# refuses to create through a dangling symlink; resolve it first.
mkdir -p "$(readlink -m /usr/local/bin)"
tar -xzf /tmp/fisherman.tar.gz -C "$(readlink -m /usr/local/bin)" fisherman
rm -f /tmp/fisherman.tar.gz
/usr/local/bin/fisherman --version

# ── Polkit: the shared installer action and the live-user rule ───────────────
mkdir -p /usr/share/polkit-1/actions
cat > /usr/share/polkit-1/actions/org.tunaos.Installer.policy << 'POLICYEOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC
  "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
  "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="org.tunaos.Installer.install">
    <description>Install an operating system to disk</description>
    <message>Authentication is required to install an operating system</message>
    <icon_name>drive-harddisk</icon_name>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>yes</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/local/bin/fisherman</annotate>
    <annotate key="org.freedesktop.policykit.exec.allow_gui">true</annotate>
  </action>
</policyconfig>
POLICYEOF

# The GNOME frontend stages fisherman to a private host path and runs it
# through plain pkexec (org.freedesktop.policykit.exec), so the rule covers
# both actions.
mkdir -p /etc/polkit-1/rules.d
cat > /etc/polkit-1/rules.d/99-live-installer.rules << EOF
polkit.addRule(function(action, subject) {
    if ((action.id === "org.freedesktop.policykit.exec" ||
         action.id === "org.tunaos.Installer.install") &&
            subject.user === "${LIVE_USER}" && subject.local) {
        return polkit.Result.YES;
    }
});
EOF

# ── Live network defaults ─────────────────────────────────────────────────────
mkdir -p /usr/lib/tmpfiles.d
echo "f /etc/hostname 0644 - - - ${SIBLING_LIVE_HOSTNAME}" > /usr/lib/tmpfiles.d/live-hostname.conf
