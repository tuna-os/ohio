#!/usr/bin/bash
# System proof on the installed system that plain-test-qemu left running
# with DESKTOP_PROOF=1, logged in to Tuna automatically. It covers fixes
# found on real hardware (an Intel Meteor Lake laptop) that a VM can still
# show:
#
#   - fstrim.timer, the weekly TRIM, is enabled and waiting;
#   - LocalSearch: D-Bus activation of org.freedesktop.Tracker3.Miner.Files
#     answers, rather than timing out after 120 s;
#   - GeoClue admits Tuna's shell as its location agent;
#   - NetworkManager loads every device plugin (no "undefined symbol");
#   - avahi is the only mDNS stack: it is active and warns of no other,
#     systemd-resolved's mDNS is off, and the system's own .local name
#     resolves through nss-mdns;
#   - the initramfs carries early CPU microcode, mei_gsc_proxy and the
#     wireless regulatory database, and the kernel loaded regulatory.db;
#   - pam_oo7 logs nothing about the password when gdm-password
#     authenticates (scripts/pam-auth-check.py runs that stack);
#   - what logging in with a security key needs is installed, and without a key
#     its PAM service refuses the password;
#   - Adwaita Sans and Adwaita Mono are the default sans-serif and monospace
#     fonts;
#   - fc-match picks the JP, SC, TC or HK Noto CJK family for ja, zh-cn, zh-tw
#     and zh-hk (#585);
#   - the default session runs Runa, and the GTK fallback session is installed;
#   - Tuna's built-in Dash to Dock is on and shows for the fresh account
#     (files/dconf/09-tuna-dock), as Dakota's extension does;
#   - Tuna's built-in Blur my Shell is on and blurs behind the bar
#     (files/dconf/10-tuna-blur);
#   - tuna-identityd, its user unit and its D-Bus activation file are
#     installed, and D-Bus activation of org.tunaos.Identity1 answers;
#   - after the Tuna login, the boot transaction finished: no systemd job
#     left (plymouth-quit-wait), multi-user.target and graphical.target
#     active, the system not "starting", and Power Profiles answers on D-Bus;
#   - ohio-bluefin-cli-migrate.service runs at login, moves a stand-in for
#     Bluefin's old bluefin-cli to tuna-os/tap, and a terminal greets once.
#     A pull request run whose payload lacks the hook runs this checkout's
#     hook and unit instead. That proves the move and the single greeting
#     under the real systemd and Homebrew, but not that the image ships the
#     hook or that it starts at login; an image with the hook proves those.
#   - ipp-usb, its unit and its udev rule are installed;
#   - systemd-tmpfiles logs no error for the /srv link or the read-only /;
#   - gvfs ships the OneDrive backend (.mount file and its daemon);
#   - automatic updates run from tuna-update's timers, and uupd's is off;
#   - the shell's update indicator reads the image status tuna-update
#     publishes;
#   - in scroll mode, a window that draws its own size is told its column
#     size again;
#   - `ujust toggle-virtualisation`, answered on a real terminal, enables and
#     starts libvirt's local sockets, system libvirt then answers virsh, and a
#     second run disables them again (#597). A payload without the recipe runs
#     this checkout's system.just instead.
# Known issues (KNOWN lines) are reported without failing.
#
#   system-proof.sh <ssh_port> <user> <password> <log>
#
# OHIO_SYSTEM_PROOF=optional skips it, with a warning, when the installed
# payload predates these fixes (a pull request installs :testing). The
# bluefin-cli and virtualisation checks are the exceptions described above.
# Needs sshpass on the host; the user has passwordless sudo
# (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}; LOG=${4:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password
      -o ServerAliveInterval=5 -o ServerAliveCountMax=12)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$(dirname "$LOG")"

# The workflow also runs this after a failed plain test, which may have left no
# installed system. That is a failure, not an old payload.
unreachable() {
    echo "::error::system proof failed: the installed system is unreachable over SSH" | tee "$LOG"
    echo "OHIO_SYSTEM_PROOF_FAIL" >&2
    exit 1
}
reachable=""
for _ in $(seq 1 60); do
    "${SSH[@]}" true 2>/dev/null && { reachable=1; break; }
    sleep 5
done
[ -n "$reachable" ] || unreachable

payload=0
"${SSH[@]}" test -e /usr/share/fontconfig/conf.avail/56-ohio-adwaita-fonts.conf || payload=$?
# 1 is test's own "no such file"; anything else is SSH failing.
[ "$payload" -le 1 ] || unreachable
if [ "$payload" = 1 ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "::warning::the installed payload predates the system fixes; system proof skipped" | tee "$LOG"
        exit 0
    fi
fi

for helper in initramfs-list.py pam-auth-check.py check_desktop_entries.py \
        strip-own-size.js strip_own_size.py; do
    sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT" "$HERE/$helper" "${USER_NAME}@127.0.0.1:/var/tmp/$helper"
done

# Used when the installed payload predates the hook; the guest then fails if
# either file is missing.
for file in ohio-bluefin-cli-migrate ohio-bluefin-cli-migrate.service; do
    sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT" "$HERE/../files/tuna/bluefin-cli-migrate/$file" \
        "${USER_NAME}@127.0.0.1:/var/tmp/$file" || echo "::warning::could not copy $file to the installed system"
done

# Used when the installed payload has no toggle-virtualisation recipe.
sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT" "$HERE/../files/just-overrides/system.just" \
    "${USER_NAME}@127.0.0.1:/var/tmp/system.just" || echo "::warning::could not copy system.just to the installed system"

# Printed as it runs, so a check that hangs is the last one in the job's log.
# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" "USER_NAME=$USER_NAME PASSWORD=$PASSWORD OHIO_SYSTEM_PROOF=${OHIO_SYSTEM_PROOF:-required} OHIO_TARGETS_PROOF=${OHIO_TARGETS_PROOF:-required} bash -s" 2>&1 <<'GUEST' | tee "$LOG" && status=0 || status=$?
set -uo pipefail
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
fails=0
ok() { echo "  ok: $*"; }
fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }
journal() { sudo -n journalctl -b --no-pager -o cat "$@"; }

echo "Boot tmpfiles"
# bluefin-stack.bst overrides the stock home.conf and root.conf (#593).
if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ] && grep -q '^q /srv ' /usr/lib/tmpfiles.d/home.conf; then
    echo "  skipped: the installed payload predates the tmpfiles.d override"
elif ! log=$(journal -t systemd-tmpfiles); then
    fail "could not read systemd-tmpfiles' journal"
else
    errors=$(printf '%s\n' "$log" | grep -E 'already exists and is not a directory|fchmod\(\) of / failed|Duplicate line for path "/var/srv"')
    if [ -z "$errors" ]; then
        ok "systemd-tmpfiles logged no error for /srv or /"
    else
        fail "systemd-tmpfiles errors this boot: $(printf '%s' "$errors" | tr '\n' ' ')"
    fi
fi

echo "LocalSearch"
start=$(date +%s)
if timeout 60 gdbus call --session --dest org.freedesktop.Tracker3.Miner.Files \
        --object-path /org/freedesktop/Tracker3/Miner/Files \
        --method org.freedesktop.DBus.Peer.Ping >/dev/null; then
    ok "org.freedesktop.Tracker3.Miner.Files answered in $(( $(date +%s) - start )) s"
else
    fail "org.freedesktop.Tracker3.Miner.Files did not answer within 60 s"
    systemctl --user status localsearch-3.service --no-pager 2>&1 | sed 's/^/    | /'
fi
state=$(systemctl --user is-active localsearch-3.service)
if [ "$state" = active ]; then ok "localsearch-3.service is active"; else fail "localsearch-3.service is $state"; fi

echo "Default session"
# The proof logs in to the default session, "Tuna Desktop" (tuna.desktop),
# which runs Runa, the image's only shell (elements/tuna/runa.bst).
# The checks below read that shell's lines in the journal.
shell=runa-tuna
if grep -qx 'Exec=env TUNA_SHELL_BIN=runa-tuna tuna-session' /usr/share/wayland-sessions/tuna.desktop; then
    ok "the default session runs Runa"
    if pgrep -x runa-tuna >/dev/null; then
        ok "runa-tuna is the running shell"
    else
        fail "runa-tuna is not running: $(journal | grep 'runa-tuna: ' | tail -3 | tr '\n' ' ')"
    fi
elif [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates Runa as the default session"
    shell=tuna-shell-gtk
else
    fail "tuna.desktop does not run Runa"
fi

echo "GeoClue"
# Like gnome-shell, Tuna's shell registers its agent when GeoClue's bus name
# appears, and GeoClue is D-Bus-activated by its first client (time zone,
# weather, Maps). Activate it the way a client would, then require the
# shell's latest registration attempt this boot to have succeeded (GeoClue
# may already have been running, with the shell registered then).
if gdbus call --system --dest org.freedesktop.GeoClue2 --object-path /org/freedesktop/GeoClue2/Manager \
        --method org.freedesktop.DBus.Properties.Get org.freedesktop.GeoClue2.Manager InUse >/dev/null; then
    ok "GeoClue activated over D-Bus"
else
    fail "GeoClue could not be activated over D-Bus"
fi
agent=""
for _ in $(seq 1 12); do
    agent=$(journal | grep "$shell: location agent \(not \)\?registered" | tail -1)
    [ -n "$agent" ] && break
    sleep 5
done
case "$agent" in
    *"location agent registered: tuna-shell"*) ok "$agent" ;;
    *) fail "tuna-shell is not GeoClue's agent: ${agent:-no registration logged after GeoClue was activated}"
       grep -rh '^whitelist' /etc/geoclue/geoclue.conf /etc/geoclue/conf.d/ 2>&1 | sed 's/^/    | /' ;;
esac

echo "NetworkManager"
plugins=$(journal -u NetworkManager.service | grep -E 'Loaded device plugin|failed to load plugin')
printf '%s\n' "$plugins" | sed 's/^/    | /'
if printf '%s\n' "$plugins" | grep -q 'failed to load plugin'; then fail "a NetworkManager plugin failed to load"; fi
if journal -u NetworkManager.service | grep -q 'undefined symbol'; then fail "NetworkManager logged an undefined symbol"; fi
for factory in NMWwanFactory NMBluezManager; do
    if printf '%s\n' "$plugins" | grep -q "Loaded device plugin: $factory"; then ok "loaded $factory"; else fail "$factory did not load"; fi
done

echo "mDNS"
# avahi is the only mDNS stack (elements/bluefin/network.bst), and .local
# names resolve through nss-mdns (elements/bluefin/nsswitch-sss.bst).
if [ ! -e /usr/lib/systemd/resolved.conf.d/ohio-mdns.conf ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates ohio-mdns.conf"
    else
        fail "resolved.conf.d/ohio-mdns.conf is not installed"
    fi
else
    state=""
    for _ in $(seq 1 10); do
        state=$(systemctl is-active avahi-daemon.service 2>/dev/null || true)
        [ "$state" = active ] && break
        sleep 2
    done
    if [ "$state" = active ]; then ok "avahi-daemon.service is active"; else fail "avahi-daemon.service is ${state:-unknown}"; fi
    # avahi logs its start, so an empty journal means there is no log to judge.
    # -q: without it journalctl prints "-- No entries --" for an empty one.
    avahi_log=$(journal -q -u avahi-daemon.service || true)
    stacks=$(printf '%s\n' "$avahi_log" | grep -E 'Detected another IPv[46] mDNS stack' || true)
    if [ -z "$avahi_log" ]; then
        fail "no avahi-daemon.service journal for this boot"
    elif [ -n "$stacks" ]; then
        fail "avahi detected another mDNS stack:"
        printf '%s\n' "$stacks" | sed 's/^/    | /'
    else
        ok "avahi detected no other mDNS stack this boot"
    fi
    # The machine's own name resolves even with systemd's stock file
    # (tuna-os/ohio#594), so check the line itself.
    if grep -Eq '^hosts:[^#]*[[:space:]]mdns4_minimal[[:space:]][^#]*resolve' /etc/nsswitch.conf; then
        ok "the hosts line asks mdns4_minimal before resolve"
    else
        fail "the hosts line lacks mdns4_minimal before resolve: $(grep '^hosts:' /etc/nsswitch.conf)"
    fi
    resolved=$(timeout 10 resolvectl mdns 2>&1 || true)
    if printf '%s\n' "$resolved" | grep -Eq '^Global: no[[:space:]]*$' &&
       ! printf '%s\n' "$resolved" | grep -Eq '^Link .*: yes[[:space:]]*$'; then
        ok "systemd-resolved's mDNS is off globally and on every link"
    else
        fail "systemd-resolved's mDNS is not off:"
        printf '%s\n' "$resolved" | sed 's/^/    | /'
    fi
    # avahi renames the host on a conflict, so ask it for the name each time.
    fqdn=""; module_addr=""; hosts_addr=""
    for _ in $(seq 1 10); do
        fqdn=$(timeout 10 busctl --system call org.freedesktop.Avahi / org.freedesktop.Avahi.Server GetHostNameFqdn 2>/dev/null |
            sed -n 's/^s "\(.*\)"$/\1/p')
        if [ -n "$fqdn" ]; then
            module_addr=$(timeout 10 getent -s hosts:mdns4_minimal ahostsv4 "$fqdn" | awk 'NR == 1 { print $1 }')
            hosts_addr=$(timeout 10 getent ahostsv4 "$fqdn" | awk 'NR == 1 { print $1 }')
            [ -n "$module_addr" ] && [ -n "$hosts_addr" ] && break
        fi
        sleep 2
    done
    if [ -z "$fqdn" ]; then
        fail "avahi gave no host name over D-Bus"
    else
        if [ -n "$module_addr" ]; then ok "nss-mdns resolves $fqdn to $module_addr"; else fail "nss-mdns does not resolve $fqdn"; fi
        if [ -n "$hosts_addr" ]; then ok "the hosts line resolves $fqdn to $hosts_addr"; else fail "the hosts line does not resolve $fqdn"; fi
    fi
fi

echo "Enterprise login clients (#116)"
# realmd cannot install packages on a bootc image, so the Kerberos client
# tools and the LDAP client must already be present.
missing=""
for tool in kinit klist kdestroy ldapsearch adcli; do
    command -v "$tool" >/dev/null 2>&1 || missing="$missing $tool"
done
ldso=$(/sbin/ldconfig -p 2>/dev/null || ldconfig -p 2>/dev/null || true)
case "$ldso" in *libldap.so*) ;; *) missing="$missing libldap" ;; esac
# Samba support libraries and ding-libs that SSSD links against.
for lib in libtalloc.so.2 libtevent.so.0 libtdb.so.1 libldb.so.2 libdhash.so.1 libini_config.so.5; do
    case "$ldso" in *"$lib"*) ;; *) missing="$missing $lib" ;; esac
done
# Home directories for directory users come from Linux-PAM, not oddjob.
pam_dir=""
for d in /usr/lib64/security /usr/lib/security /usr/lib/x86_64-linux-gnu/security /usr/lib/aarch64-linux-gnu/security; do
    [ -e "$d/pam_mkhomedir.so" ] && pam_dir=$d
done
[ -n "$pam_dir" ] || missing="$missing pam_mkhomedir.so"
[ -e "$pam_dir/pam_sss.so" ] || missing="$missing pam_sss.so"
# PAM and NSS wiring: pam_localuser must keep local users safe beside pam_sss.
for f in /etc/pam.d/system-auth /etc/pam.d/password-auth; do
    for mod in pam_sss.so pam_localuser.so; do
        grep -q "$mod" "$f" 2>/dev/null || missing="$missing $f:$mod"
    done
done
grep -Eq '^passwd:.*[[:space:]]sss([[:space:]]|$)' /etc/nsswitch.conf 2>/dev/null || missing="$missing nsswitch-sss"
getent passwd root >/dev/null 2>&1 || missing="$missing getent-passwd-root"
# SSSD and its Kerberos credential cache server.
for bin in sssd sssctl; do
    command -v "$bin" >/dev/null 2>&1 || missing="$missing $bin"
done
sssd_libexec=$(find /usr/libexec /usr/lib /usr/lib64 -maxdepth 3 -name sssd_kcm -type f 2>/dev/null | head -n 1 || true)
[ -n "$sssd_libexec" ] || missing="$missing sssd_kcm"
# GOA's Kerberos provider ships goa-identity-service; it is built only with
# -Dkerberos=true.
goa_identity=$(find /usr/libexec /usr/lib /usr/lib64 -maxdepth 2 -name goa-identity-service -type f 2>/dev/null | head -n 1 || true)
[ -n "$goa_identity" ] || missing="$missing goa-identity-service"
if [ -z "$missing" ]; then
    ok "kinit, klist, kdestroy, ldapsearch, adcli, libldap, libtalloc, libtevent, libtdb, libldb, libdhash, libini_config, sssd, sssctl, sssd_kcm, pam_sss.so, pam_mkhomedir.so and goa-identity-service are installed, PAM and NSS are wired for sss, and root still resolves"
elif [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates the enterprise login clients (missing:$missing)"
else
    fail "not installed:$missing"
fi

echo "Identity service (#385)"
# tuna-identityd is D-Bus activated: the binary, its user unit and the
# activation file must all be there.
missing=""
[ -x /usr/bin/tuna-identityd ] || missing="$missing /usr/bin/tuna-identityd"
unit=/usr/lib/systemd/user/tuna-identityd.service
activation=/usr/share/dbus-1/services/org.tunaos.Identity1.service
for line in ExecStart=/usr/bin/tuna-identityd BusName=org.tunaos.Identity1; do
    grep -qxF "$line" "$unit" 2>/dev/null || missing="$missing $unit:$line"
done
for line in Name=org.tunaos.Identity1 SystemdService=tuna-identityd.service; do
    grep -qxF "$line" "$activation" 2>/dev/null || missing="$missing $activation:$line"
done
if [ -z "$missing" ]; then
    ok "tuna-identityd, its user unit and its D-Bus activation file are installed"
elif [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates tuna-identityd (missing:$missing)"
else
    fail "not installed:$missing"
fi

echo "Initramfs"
kver=$(uname -r)
listing=$(python3 -I /var/tmp/initramfs-list.py "/usr/lib/modules/$kver/initramfs.img")
first=$(printf '%s\n' "$listing" | sed -n '/^# segment 1 /,/^# segment 2 /p')
for f in kernel/x86/microcode/GenuineIntel.bin kernel/x86/microcode/AuthenticAMD.bin; do
    if printf '%s\n' "$first" | grep -qx "$f"; then ok "early microcode: $f"; else fail "no $f in the initramfs's uncompressed first archive"; fi
done
for pattern in '/mei_gsc_proxy\.ko' 'usr/lib/firmware/regulatory\.db' 'usr/lib/firmware/regulatory\.db\.p7s'; do
    hit=$(printf '%s\n' "$listing" | grep -E "$pattern" | head -1)
    if [ -n "$hit" ]; then ok "initramfs has $hit"; else fail "initramfs has no ${pattern//\\/}"; fi
done
if sudo -n journalctl -k -b --no-pager -o cat | grep -q 'failed to load regulatory.db'; then
    fail "the kernel could not load regulatory.db"
else
    ok "the kernel loaded regulatory.db"
fi

echo "pam_oo7"
grep -q 'pam_oo7.so' /etc/pam.d/gdm-password && ok "gdm-password runs pam_oo7" || fail "gdm-password has no pam_oo7"
! grep -q 'pam_gnome_keyring.so' /etc/pam.d/gdm-password && ok "gdm-password has no pam_gnome_keyring" || fail "gdm-password still references pam_gnome_keyring"
if [ -e /etc/pam.d/gdm-autologin ]; then
    grep -q 'pam_oo7.so' /etc/pam.d/gdm-autologin && ok "gdm-autologin runs pam_oo7" || fail "gdm-autologin has no pam_oo7"
    ! grep -q 'pam_gnome_keyring.so' /etc/pam.d/gdm-autologin && ok "gdm-autologin has no pam_gnome_keyring" || fail "gdm-autologin still references pam_gnome_keyring"
fi
# GDM dropped its gdm-pin service in 41.3; the file loaded pam_pin.so, which
# nothing ships (elements/tuna/greeter.bst removes it).
[ ! -e /etc/pam.d/gdm-pin ] && ok "no vestigial /etc/pam.d/gdm-pin" || fail "/etc/pam.d/gdm-pin is installed again"
since=$(date '+%Y-%m-%d %H:%M:%S')
sleep 1
sudo -n python3 -I /var/tmp/pam-auth-check.py gdm-password "$USER_NAME" "$PASSWORD" | sed 's/^/    | /'
[ "${PIPESTATUS[0]}" = 0 ] && ok "gdm-password authenticated $USER_NAME" || fail "gdm-password did not authenticate $USER_NAME"
if [ -x /usr/libexec/tuna-login-passkeys ]; then
    # A key can't be plugged in here; tuna-desktop's runa/vm/drive does that.
    echo "security keys (gdm-passkey)"
    for tool in pamu2fcfg fido2-token pkexec; do
        command -v "$tool" >/dev/null && ok "$tool is installed" || fail "$tool is not installed"
    done
    hook=/etc/shadow-maint/userdel-post.d/50-tuna-login-passkeys
    [ -x "$hook" ] && ok "a deleted user's keys are removed by $hook" || fail "$hook is not installed"
    grep -o 'pam_[a-z0-9_]*\.so' /usr/lib/pam.d/gdm-passkey | sort -u | while read -r module; do
        find /usr/lib /usr/lib64 -path "*/security/$module" -print -quit 2>/dev/null | grep -q . || echo "$module"
    done >/var/tmp/passkey-modules
    [ ! -s /var/tmp/passkey-modules ] && ok "gdm-passkey's PAM modules are installed" || fail "gdm-passkey needs $(tr '\n' ' ' </var/tmp/passkey-modules)"
    if sudo -n python3 -I /var/tmp/pam-auth-check.py gdm-passkey "$USER_NAME" "$PASSWORD" >/dev/null 2>&1; then
        fail "gdm-passkey let $USER_NAME in with the password and no key"
    else
        ok "gdm-passkey lets nobody in without a key"
    fi
fi
sleep 2
# ohio-pam-keyring-migrate.service's own description and messages name
# pam_gnome_keyring.so; they are not faults (its result is checked below).
keyring_faults=$(journal | grep -E 'pam_gnome_keyring\.so' | grep -v 'ohio-pam-keyring-migrate' || true)
if [ -n "$keyring_faults" ]; then
    fail "pam_gnome_keyring errors reported in this boot's journal:"
    printf '%s\n' "$keyring_faults" | sed 's/^/    | /'
else
    ok "no pam_gnome_keyring errors in this boot's journal"
fi
leak=$(journal | grep -E 'PAM_AUTHTOK|authentication token of length|password of length|old=[0-9]+ bytes' || true)
if [ -n "$leak" ]; then
    fail "the journal mentions the password:"
    printf '%s\n' "$leak" | sed 's/^/    | /'
else
    ok "no PAM_AUTHTOK or password length in this boot's journal"
fi
sudo -n journalctl --since "$since" --no-pager -o cat | grep -i oo7 | sed 's/^/    | /' || true
if [ ! -x /usr/libexec/ohio-pam-keyring-migrate ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates ohio-pam-keyring-migrate"
    else
        fail "/usr/libexec/ohio-pam-keyring-migrate is not installed"
    fi
else
    if /usr/libexec/ohio-pam-keyring-migrate check; then
        ok "ohio-pam-keyring-migrate check passed on live /etc/pam.d"
    else
        fail "ohio-pam-keyring-migrate check reported obsolete pam_gnome_keyring.so references"
    fi
    kmig_state=$(systemctl is-failed ohio-pam-keyring-migrate.service 2>/dev/null || true)
    if [ "$kmig_state" != "failed" ]; then
        ok "ohio-pam-keyring-migrate.service state is ${kmig_state:-inactive}"
    else
        fail "ohio-pam-keyring-migrate.service is failed"
    fi
fi

echo "PAM modules"
pam_faults=$(journal | grep -E 'PAM unable to dlopen|PAM adding faulty module' || true)
if [ -n "$pam_faults" ]; then
    fail "faulty PAM module(s) reported this boot:"
    printf '%s\n' "$pam_faults" | sed 's/^/    | /'
else
    ok "no faulty PAM module errors in this boot's journal"
fi
for svc in gdm-password gdm-autologin; do
    [ -e "/etc/pam.d/${svc}" ] && ok "/etc/pam.d/${svc} present" || fail "/etc/pam.d/${svc} missing"
done
if [ ! -x /usr/libexec/ohio-pam-migrate ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates ohio-pam-migrate"
    else
        fail "/usr/libexec/ohio-pam-migrate is not installed"
    fi
else
    if /usr/libexec/ohio-pam-migrate check; then
        ok "ohio-pam-migrate check passed on live /etc/pam.d"
    else
        fail "ohio-pam-migrate check reported incompatible PAM configuration"
    fi
    mig_state=$(systemctl is-failed ohio-pam-migrate.service 2>/dev/null || true)
    if [ "$mig_state" != "failed" ]; then
        ok "ohio-pam-migrate.service state is ${mig_state:-inactive}"
    else
        fail "ohio-pam-migrate.service is failed"
    fi
fi

echo "NVIDIA migration"
if [ ! -x /usr/libexec/ohio-nvidia-migrate ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates ohio-nvidia-migrate"
    else
        fail "/usr/libexec/ohio-nvidia-migrate is not installed"
    fi
else
    if /usr/libexec/ohio-nvidia-migrate check; then
        ok "ohio-nvidia-migrate check passed"
    else
        fail "ohio-nvidia-migrate check reported leftover NVIDIA configuration"
    fi
    nvmig_state=$(systemctl is-failed ohio-nvidia-migrate.service 2>/dev/null || true)
    if [ "$nvmig_state" != "failed" ]; then
        ok "ohio-nvidia-migrate.service state is ${nvmig_state:-inactive}"
    else
        fail "ohio-nvidia-migrate.service is failed"
    fi
fi

echo "Fonts"
for pair in "sans-serif:Adwaita Sans" "system-ui:Adwaita Sans" "monospace:Adwaita Mono"; do
    generic=${pair%%:*}; want=${pair#*:}
    got=$(fc-match -f '%{family[0]}' "$generic")
    if [ "$got" = "$want" ]; then ok "fc-match $generic = $got"; else fail "fc-match $generic = $got, not $want"; fi
done
# CJK fonts (#585): each language gets its own Noto CJK family, not KR.
if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ] && grep -q 'CJK JA<' /etc/fonts/conf.d/65-noto-cjk.conf; then
    echo "  skipped: the installed payload predates the Noto CJK family names fix"
else
    for pair in ja:JP zh-cn:SC zh-tw:TC zh-hk:HK; do
        lang=${pair%%:*}; region=${pair#*:}
        for family in "sans-serif:Sans" "serif:Serif" "monospace:Sans Mono"; do
            generic=${family%%:*}; want="Noto ${family#*:} CJK $region"
            got=$(fc-match -f '%{family[0]}' "$generic:lang=$lang")
            if [ "$got" = "$want" ]; then ok "fc-match $generic:lang=$lang = $got"; else fail "fc-match $generic:lang=$lang = $got, not $want"; fi
        done
    done
fi

echo "Tuna dock"
# Ohio ships Tuna's built-in Dash to Dock on (files/dconf/09-tuna-dock), as
# Dakota ships the extension: a fresh account's session shows it.
if ! gsettings list-keys org.tuna.shell.dock 2>/dev/null | grep -qx multi-monitor ||
   [ ! -e /etc/dconf/db/distro.d/09-tuna-dock ]; then
    # A pull request installs :testing, which has the dock and its default
    # only once the tuna-desktop bump and this keyfile have merged.
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates Tuna's dock or its Ohio default"
    else
        fail "org.tuna.shell.dock or files/dconf/09-tuna-dock is not installed"
    fi
else
    got=$(gsettings get org.tuna.shell.dock enabled)
    if [ "$got" = true ]; then ok "org.tuna.shell.dock enabled = true from the distro database"; else fail "org.tuna.shell.dock enabled = $got"; fi
    # The shell logs each time the dock shows or hides.
    shown=""
    for _ in $(seq 1 30); do
        shown=$(journal --grep "$shell: dock shown" | tail -1 || true)
        [ -n "$shown" ] && break
        sleep 2
    done
    if [ -n "$shown" ]; then ok "the dock is shown in the logged-in session"; else fail "the session never showed the dock"; fi
fi

echo "Tuna blur"
# Ohio ships Tuna's built-in Blur my Shell on (files/dconf/10-tuna-blur),
# as Dakota ships the extension. GTK 4.24 sends the bar's backdrop-filter
# as an ext-background-effect region and the compositor blurs behind it.
if [ ! -e /etc/dconf/db/distro.d/10-tuna-blur ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates Tuna's blur default"
    else
        fail "files/dconf/10-tuna-blur is not installed"
    fi
else
    got=$(gsettings get org.tuna.shell.blur enabled)
    if [ "$got" = true ]; then ok "org.tuna.shell.blur enabled = true from the distro database"; else fail "org.tuna.shell.blur enabled = $got"; fi
    blurred=""
    for _ in $(seq 1 30); do
        blurred=$(journal --grep "$shell: shell blur: panel true" | tail -1 || true)
        [ -n "$blurred" ] && break
        sleep 2
    done
    if [ -n "$blurred" ]; then
        ok "the session blurs behind the bar ($blurred)"
    else
        fail "the session never blurred the bar: $(journal --grep "$shell: shell blur" | tail -2 | tr '\n' ' ')"
    fi
fi

echo "Desktop entries"
if [ -f /usr/share/applications/cups.desktop ] &&
   grep -q '^Exec=htmlview ' /usr/share/applications/cups.desktop &&
   [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates the Manage Printing launcher fix"
else
    if grep -Eq '^Exec=(/usr/bin/)?xdg-open http://localhost:631/' /usr/share/applications/cups.desktop 2>/dev/null; then
        ok "cups.desktop launches via xdg-open"
    else
        fail "cups.desktop does not launch via xdg-open"
    fi
    if python3 -I /var/tmp/check_desktop_entries.py --root /; then
        ok "all unguarded desktop entries resolve to executables"
    else
        fail "unguarded desktop entry has an unresolved launch command"
    fi
fi

echo "IPP over USB"
# elements/bluefin/ipp-usb.bst: udev starts ipp-usb.service, which runs
# /sbin/ipp-usb, when an IPP-over-USB printer or scanner is plugged in. The VM
# has none, so only the files are checked.
if [ ! -e /usr/lib/udev/rules.d/71-ipp-usb.rules ] && [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates ipp-usb"
else
    if [ -x /sbin/ipp-usb ]; then ok "/sbin/ipp-usb is installed"; else fail "/sbin/ipp-usb is missing"; fi
    for file in /usr/lib/systemd/system/ipp-usb.service /usr/lib/udev/rules.d/71-ipp-usb.rules; do
        if [ -e "$file" ]; then ok "$file is installed"; else fail "$file is missing"; fi
    done
fi

echo "seatd"
if [ ! -e /usr/lib/systemd/system-preset/80-seatd.preset ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates 80-seatd.preset"
    else
        fail "/usr/lib/systemd/system-preset/80-seatd.preset is not installed"
    fi
else
    enabled=$(systemctl is-enabled seatd.service 2>/dev/null || true)
    if [ "$enabled" = disabled ]; then ok "seatd.service is disabled"; else fail "seatd.service is $enabled"; fi
    if systemctl is-failed --quiet seatd.service; then
        fail "seatd.service is failed"
    else
        ok "seatd.service is not failed"
    fi
fi

echo "fstrim"
# elements/bluefin/fstrim.bst.
if [ ! -e /usr/lib/systemd/system-preset/80-fstrim.preset ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates 80-fstrim.preset"
    else
        fail "/usr/lib/systemd/system-preset/80-fstrim.preset is not installed"
    fi
else
    state="$(systemctl is-enabled fstrim.timer 2>/dev/null)/$(systemctl is-active fstrim.timer 2>/dev/null)"
    if [ "$state" = enabled/active ]; then ok "fstrim.timer is enabled and waiting"; else fail "fstrim.timer is $state"; fi
fi

echo "Tuna extensions"
# Ohio enables Valent, CommandMenu and BudsLink by default
# (files/tuna-extensions/zz3-tuna-extensions.gschema.override). A fresh
# account keeps those defaults after one-shot GNOME migration without
# BrokenPipe errors from discarded processes.
if [ ! -e /usr/share/glib-2.0/schemas/zz3-tuna-extensions.gschema.override ]; then
    if [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
        echo "  skipped: the installed payload predates Tuna extension defaults"
    else
        fail "files/tuna-extensions/zz3-tuna-extensions.gschema.override is not installed"
    fi
else
    migrated=$(gsettings get org.tuna.shell.extensions gnome-migrated)
    if [ "$migrated" = true ]; then ok "gnome-migrated = true"; else fail "gnome-migrated = $migrated"; fi
    enabled=$(gsettings get org.tuna.shell.extensions enabled-extensions)
    for ext in org.tuna.extensions.Valent org.tuna.extensions.CommandMenu org.tuna.extensions.BudsLink; do
        if printf '%s\n' "$enabled" | grep -q "'$ext'"; then
            ok "enabled-extensions includes $ext"
        else
            fail "enabled-extensions missing $ext ($enabled)"
        fi
    done
    ext_report=""
    for _ in $(seq 1 15); do
        ext_json=$(busctl --user --json=short call org.tuna.Shell.Extensions \
            /org/tuna/Shell/Extensions org.tuna.Shell.Extensions List 2>/dev/null || true)
        if [ -n "$ext_json" ]; then
            ext_report=$(printf '%s' "$ext_json" | python3 -I -c '
import json, sys
want = {"org.tuna.extensions.Valent", "org.tuna.extensions.CommandMenu", "org.tuna.extensions.BudsLink"}
rows = json.loads(json.loads(sys.stdin.read())["data"][0])
by_id = {r.get("id"): r for r in rows if isinstance(r, dict)}
missing = sorted(want - by_id.keys())
disabled = sorted(k for k in want & by_id.keys() if not by_id[k].get("enabled"))
failed = sorted("{}:{}".format(k, by_id[k].get("state")) for k in want & by_id.keys() if by_id[k].get("state") == "failed")
if not missing and not disabled and not failed:
    print("OK")
else:
    print(f"missing={missing} disabled={disabled} failed={failed}")
' 2>/dev/null || true)
            [ "$ext_report" = "OK" ] && break
        fi
        sleep 2
    done
    if [ "$ext_report" = "OK" ]; then
        ok "org.tuna.Shell.Extensions.List reports Valent, CommandMenu and BudsLink enabled"
    else
        fail "org.tuna.Shell.Extensions.List check failed: ${ext_report:-no reply}"
    fi
    pipes=$(journal | grep -E 'tuna-ext-.*BrokenPipe' || true)
    if [ -n "$pipes" ]; then
        fail "extension process logged BrokenPipe:"
        printf '%s\n' "$pipes" | sed 's/^/    | /'
    else
        ok "no BrokenPipe errors from tuna-ext-* in this boot's journal"
    fi
fi

echo "Scroll mode"
# A window that draws its own size after its first configure must be told its
# column size again, not shown squeezed into the column (tuna-desktop#3698).
layout=$(gsettings get org.tuna.shell.wm layout-mode)
gsettings set org.tuna.shell.wm layout-mode scrolling
sleep 2
display=$(systemctl --user show-environment | sed -n 's/^WAYLAND_DISPLAY=//p')
WAYLAND_DISPLAY=${display:-wayland-0} GDK_BACKEND=wayland WAYLAND_DEBUG=1 \
    timeout 30 gjs /var/tmp/strip-own-size.js >/dev/null 2>/var/tmp/strip-own-size.log
if result=$(python3 -I /var/tmp/strip_own_size.py /var/tmp/strip-own-size.log); then
    ok "scroll mode: $result"
else
    fail "scroll mode: $result"
fi
gsettings set org.tuna.shell.wm layout-mode "$layout"

echo "Cloud drive backends"
# Google Drive is absent on purpose: gvfs is built with -Dgoogle=false because libgdata needs libsoup 2.
for backend in onedrive; do
    mount=/usr/share/gvfs/mounts/$backend.mount
    if [ ! -f "$mount" ]; then
        fail "$mount is not installed"
        continue
    fi
    exe=$(sed -n 's/^Exec=//p' "$mount" | head -1)
    if [ -n "$exe" ] && [ -x "$exe" ]; then
        ok "$backend.mount runs $exe"
    else
        fail "$backend.mount names ${exe:-no Exec}, which is not an executable"
    fi
done

echo "Tuna identity service"
# "Identity service (#385)" above reports missing files.
if [ -x /usr/bin/tuna-identityd ]; then
    # The test account has no Matrix account, so WhoAmI must say so. gdbus,
    # because busctl prints the error's message without its name.
    reply=$(timeout 60 gdbus call --session --dest org.tunaos.Identity1 \
        --object-path /org/tunaos/Identity1 --method org.tunaos.Identity1.WhoAmI 2>&1 || true)
    case "$reply" in
        *org.tunaos.Identity1.Error.NoAccount*) ok "WhoAmI activated the daemon: NoAccount" ;;
        *) fail "WhoAmI did not return NoAccount: ${reply:-no reply}"
           systemctl --user status tuna-identityd.service --no-pager 2>&1 | sed 's/^/    | /' ;;
    esac
else
    echo "  skipped: tuna-identityd is not installed"
fi

echo "Automatic updates"
# elements/tuna/updates.bst, in place of uupd.
if [ -f /usr/lib/systemd/system/tuna-update.timer ]; then
    state="$(systemctl is-enabled tuna-update.timer 2>/dev/null)/$(systemctl is-active tuna-update.timer 2>/dev/null)"
    if [ "$state" = enabled/active ]; then ok "tuna-update.timer is enabled and waiting"; else fail "tuna-update.timer is $state"; fi
    if systemctl --user is-active --quiet tuna-update-flatpak.timer; then
        ok "the user's Flatpak update timer is waiting"
    else
        fail "tuna-update-flatpak.timer is not active in the user session"
    fi
    for unit in uupd.timer bootc-fetch-apply-updates.timer; do
        if systemctl is-enabled --quiet "$unit" 2>/dev/null; then fail "$unit is still enabled"; else ok "$unit is not enabled"; fi
    done
elif [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates tuna-update"
else
    fail "tuna-update.timer is not installed"
fi

# composefs has no /run/ostree-booted, so the shell has to read the status
# tuna-update publishes (tuna-os/tuna-desktop#3713).
if grep -qa 'tuna-update/bootc-status\.json' /usr/bin/runa-tuna 2>/dev/null; then
    ok "the update indicator reads the published image status"
elif [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    echo "  skipped: the installed payload predates the update indicator fix"
else
    fail "the update indicator never shows a system image update on composefs"
fi

echo "System virtualisation (#597)"
# The sockets toggle-virtualisation enables (files/just-overrides/system.just).
virt_sockets=()
virt_services=()
for driver in qemu interface network nodedev nwfilter secret storage; do
    virt_sockets+=("virt${driver}d.socket" "virt${driver}d-ro.socket" "virt${driver}d-admin.socket")
    virt_services+=("virt${driver}d.service")
done
virt_sockets+=(virtlogd.socket virtlogd-admin.socket virtlockd.socket virtlockd-admin.socket)
virt_services+=(virtlogd.service virtlockd.service)
virt_state() { echo "$(systemctl is-enabled "$1" 2>/dev/null)/$(systemctl is-active "$1" 2>/dev/null)"; }
# The sockets that are on: enabled, or active.
virt_on() {
    local unit
    for unit in "${virt_sockets[@]}"; do
        case "$(virt_state "$unit")" in enabled/*|*/active) printf '%s ' "$unit" ;; esac
    done
}
# Run the recipe on a real terminal and answer its gum confirm.
virt_toggle() {
    local status
    # Repeat `y`: gum's terminal queries may swallow one.
    for _ in $(seq 1 60); do sleep 2; printf y; done 2>/dev/null |
        TERM=xterm-256color timeout 120 python3 -I -c '
import os, pty, sys
sys.exit(os.waitstatus_to_exitcode(pty.spawn(sys.argv[1:])))
' "${virt_recipe[@]}" toggle-virtualisation >/var/tmp/toggle-virtualisation.log 2>&1
    status=${PIPESTATUS[1]}
    tr -d '\r' </var/tmp/toggle-virtualisation.log | sed 's/\x1b\[[0-9;?]*[a-zA-Z]//g; s/^/    | /'
    return "$status"
}
virt_recipe=()
if ujust --summary 2>/dev/null | tr ' ' '\n' | grep -qx toggle-virtualisation; then
    virt_recipe=(ujust)
    echo "  note: running toggle-virtualisation with the image's ujust"
elif [ -s /var/tmp/system.just ]; then
    virt_recipe=(just --justfile /var/tmp/system.just)
    echo "  note: the image's ujust has no toggle-virtualisation; running this checkout's system.just"
fi
on=$(virt_on)
if [ "${#virt_recipe[@]}" = 0 ]; then
    fail "the image has no toggle-virtualisation, and this checkout's system.just could not be copied to /var/tmp"
elif [ -n "$on" ]; then
    fail "enabled or active before the recipe ran: $on"
else
    if virt_toggle; then
        ok "toggle-virtualisation exited 0"
    else
        fail "toggle-virtualisation exited $? when enabling"
    fi
    wrong=""
    for unit in "${virt_sockets[@]}"; do
        state=$(virt_state "$unit")
        [ "$state" = enabled/active ] || wrong="$wrong $unit=$state"
    done
    if [ -z "$wrong" ]; then ok "all ${#virt_sockets[@]} sockets are enabled and active"; else fail "not enabled and active:$wrong"; fi
    for command in list "net-list --all"; do
        # shellcheck disable=SC2086 # the command and its option
        if reply=$(timeout 60 sudo -n virsh -c qemu:///system $command 2>&1); then
            ok "virsh -c qemu:///system $command succeeded"
        else
            fail "virsh -c qemu:///system $command: $(printf '%s' "$reply" | tr '\n' ' ')"
        fi
        printf '%s\n' "$reply" | sed 's/^/    | /'
    done
    # virtnetworkd autostarts libvirt's default network, which outlives it.
    timeout 60 sudo -n virsh -c qemu:///system net-destroy default >/dev/null 2>&1 || true
    # A second run disables only a fully enabled set; otherwise it would offer
    # to enable the rest.
    if [ -z "$wrong" ]; then
        if virt_toggle; then
            ok "toggle-virtualisation, run again, exited 0"
        else
            fail "toggle-virtualisation exited $? when disabling"
        fi
        wrong=""
        for unit in "${virt_sockets[@]}"; do
            state=$(virt_state "$unit")
            [ "$state" = disabled/inactive ] || wrong="$wrong $unit=$state"
        done
        if [ -z "$wrong" ]; then ok "all ${#virt_sockets[@]} sockets are disabled and inactive"; else fail "not disabled and inactive:$wrong"; fi
    fi
    # Whatever failed above, leave the guest as it was found.
    if [ -n "$(virt_on)" ]; then
        for unit in "${virt_sockets[@]}" "${virt_services[@]}"; do
            sudo -n systemctl disable --now "$unit" >/dev/null 2>&1 || true
        done
        on=$(virt_on)
        [ -z "$on" ] || fail "could not disable: $on"
    fi
fi

# Bugs found on real hardware whose fix is not in the image yet. They are
# reported, not failed; once one passes, turn it into ok/fail.
echo "Known issues"
known() { echo "  KNOWN: $*"; }
fixed() { echo "  FIXED: $* (make this a failing check)"; }
# Read Aloud's voice is set on GNOME Settings' Speech page only, which the
# default session does not show.
if grep -qa 'org\.tuna\.speech' /usr/bin/tuna-settings 2>/dev/null; then
    fixed "Tuna Settings has the Read Aloud settings"
else
    known "Tuna Settings has no Read Aloud voice settings"
fi
# A low-urgency notification has no banner, so a transient one is kept nowhere
# (tuna-os/tuna-desktop#3707).
marker="ohio-proof-transient-$$"
if command -v notify-send >/dev/null && notify-send -e -u low "$marker" 2>/dev/null; then
    sleep 3
    if grep -qs "$marker" "$HOME/.local/state/tuna-shell/notifications.json"; then
        known "a transient notification is kept in history"
    else
        fixed "a transient notification is not kept"
    fi
else
    echo "  skipped: could not send a notification"
fi
# After every check that reads the shell, because an unfixed runa-tuna starts a
# second shell here, and the running one is restarted about a minute later.
if [ "$shell" = runa-tuna ]; then
    version=$(timeout 10 runa-tuna --version 2>/dev/null)
    case "$version" in
        "runa-tuna "[0-9]*) fixed "runa-tuna --version prints a version" ;;
        *) known "runa-tuna --version starts a second shell" ;;
    esac
fi

echo "System targets"
# elements/tuna/tuna-desktop.bst now carries the GDM session-registration fix
# (tuna-desktop#1846), so problems here fail the proof by default.
# OHIO_TARGETS_PROOF=optional turns them into warnings.
tfail() {
    if [ "${OHIO_TARGETS_PROOF:-required}" = required ]; then
        fail "$*"
    else
        echo "  warn: $*"
    fi
}
# GDM must release Plymouth when Tuna logs in. A plymouth-quit-wait job left
# running holds multi-user.target and graphical.target open, the system stays
# "starting", and power-profiles-daemon is never activated.
settled=""
for _ in $(seq 1 24); do
    if ! systemctl list-jobs --no-legend 2>/dev/null | grep -q .; then settled=1; break; fi
    sleep 5
done
if [ -n "$settled" ]; then
    ok "no systemd jobs left after login"
else
    tfail "systemd jobs still queued after login:"
    systemctl list-jobs --after --no-pager 2>&1 | sed 's/^/    | /' || true
fi
for target in multi-user.target graphical.target; do
    state=$(systemctl is-active "$target" 2>/dev/null || true)
    if [ "$state" = active ]; then ok "$target is active"; else tfail "$target is $state"; fi
done
state=$(systemctl is-system-running 2>/dev/null || true)
case "$state" in
    running|degraded) ok "systemctl is-system-running = $state" ;;
    *) tfail "systemctl is-system-running = $state" ;;
esac
start=$(date +%s)
if timeout 30 gdbus call --system --dest org.freedesktop.UPower.PowerProfiles \
        --object-path /org/freedesktop/UPower/PowerProfiles \
        --method org.freedesktop.DBus.Peer.Ping >/dev/null; then
    ok "Power Profiles answered in $(( $(date +%s) - start )) s"
else
    tfail "org.freedesktop.UPower.PowerProfiles did not answer within 30 s"
fi

echo "bluefin-cli migration"
# Last, because it changes the Homebrew prefix.
cli_unit=ohio-bluefin-cli-migrate.service
cli_copy=""
if [ ! -x /usr/libexec/ohio-bluefin-cli-migrate ] && [ "${OHIO_SYSTEM_PROOF:-required}" = optional ]; then
    cli_copy=$HOME/.config/systemd/user/$cli_unit
fi
if [ ! -x /usr/libexec/ohio-bluefin-cli-migrate ] && [ -z "$cli_copy" ]; then
    fail "/usr/libexec/ohio-bluefin-cli-migrate is not installed"
elif [ -n "$cli_copy" ] && ! { [ -s /var/tmp/ohio-bluefin-cli-migrate ] && [ -s "/var/tmp/$cli_unit" ]; }; then
    fail "the installed payload predates ohio-bluefin-cli-migrate, and this checkout's hook and unit could not be copied to /var/tmp"
else
    if [ -n "$cli_copy" ]; then
        echo "  note: the installed payload predates ohio-bluefin-cli-migrate; testing this checkout's copy, so its start at login is not proven here"
        chmod 0755 /var/tmp/ohio-bluefin-cli-migrate
        mkdir -p "${cli_copy%/*}"
        sed 's#^ExecStart=/usr/libexec/#ExecStart=/var/tmp/#' "/var/tmp/$cli_unit" >"$cli_copy"
        systemctl --user daemon-reload
    fi
    brew_prefix=/home/linuxbrew/.linuxbrew
    cli_prop() { systemctl --user show "$cli_unit" -p "$1" --value; }
    # Wait up to 5 minutes for the unit to finish.
    cli_finished() {
        for _ in $(seq 1 60); do
            case "$(systemctl --user is-active "$cli_unit")" in
                active|activating|deactivating) sleep 5 ;;
                *) return 0 ;;
            esac
        done
        return 1
    }

    # At login: nothing above started the unit, so a condition check on record
    # is the user manager's own.
    tried=$(cli_prop ConditionTimestampMonotonic)
    if [ -n "$cli_copy" ]; then
        : # The copied unit was not there at login.
    elif [ "${tried:-0}" = 0 ]; then
        fail "the user manager never tried to start $cli_unit in this login"
    elif [ "$(cli_prop ConditionResult)" = yes ]; then
        if ! cli_finished; then
            fail "$cli_unit, started at login, still runs after 5 minutes"
        else
            result="Result=$(cli_prop Result) ExecMainStatus=$(cli_prop ExecMainStatus)"
            if [ "$result" = "Result=success ExecMainStatus=0" ]; then
                ok "$cli_unit ran at login: $result"
            else
                fail "$cli_unit ran at login: $result"
            fi
        fi
    else
        # Each condition is (type, trigger, negate, parameter, state); a
        # negative state is unmet.
        unmet=$(busctl --user --json=short get-property org.freedesktop.systemd1 \
            /org/freedesktop/systemd1/unit/ohio_2dbluefin_2dcli_2dmigrate_2eservice \
            org.freedesktop.systemd1.Unit Conditions </dev/null | python3 -I -c '
import json, sys
print(*(f"{c[0]}={c[3]}" for c in json.load(sys.stdin)["data"] if c[4] < 0))')
        if [ "$unmet" = "ConditionPathExists=$brew_prefix/Cellar" ]; then
            ok "$cli_unit was tried at login and had nothing to do: $brew_prefix/Cellar did not exist at login"
        else
            fail "$cli_unit was tried at login, but its condition was not met: ${unmet:-unknown}"
        fi
    fi

    # A switched machine: a stand-in for the release Bluefin's tap installed.
    if [ ! -w "$brew_prefix" ] || [ ! -w "$brew_prefix/Cellar" ]; then
        echo "  skipped: the switched-machine case, because $brew_prefix or its Cellar is missing or not writable by $(id -un)"
    else
        keg=$brew_prefix/Cellar/bluefin-cli/0.11.15
        rm -rf "$brew_prefix/Cellar/bluefin-cli"
        mkdir -p "$keg/bin" "$brew_prefix/opt" "$brew_prefix/bin"
        printf '#!/bin/sh\necho "bluefin-cli 0.11.15 stand-in"\n' >"$keg/bin/bluefin-cli"
        chmod 0755 "$keg/bin/bluefin-cli"
        echo '{"source": {"tap": "ublue-os/experimental-tap", "spec": "stable"}}' >"$keg/INSTALL_RECEIPT.json"
        ln -sfn ../Cellar/bluefin-cli/0.11.15 "$brew_prefix/opt/bluefin-cli"
        ln -sfn ../Cellar/bluefin-cli/0.11.15/bin/bluefin-cli "$brew_prefix/bin/bluefin-cli"

        since=$(date '+%Y-%m-%d %H:%M:%S')
        systemctl --user restart "$cli_unit"
        cli_finished || echo "    | $cli_unit still runs after 5 minutes"
        sudo -n journalctl --sync
        log=$(journal --since "$since" "_SYSTEMD_USER_UNIT=$cli_unit" + "USER_UNIT=$cli_unit")
        tap=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["source"]["tap"])' \
            "$brew_prefix/opt/bluefin-cli/INSTALL_RECEIPT.json" 2>/dev/null)
        if [ "$tap" = tuna-os/tap ]; then
            ok "$cli_unit moved the experimental-tap install to tuna-os/tap"

            # The setup from the issue: bluefin-cli's init in ~/.bashrc. Trace
            # an interactive login shell on a pty and count the greeting
            # commands it ran. /etc/profile.d/uwelcome.sh runs a bare
            # `uwelcome`, bluefin-cli's init `bluefin-cli motd show`.
            work=$(mktemp -d)
            [ ! -e ~/.bashrc ] || cp -p ~/.bashrc "$work/bashrc"
            # shellcheck disable=SC2016 # expanded by the login shell
            printf '\nexport PATH="$PATH:%s/bin"\neval "$(bluefin-cli init bash)"\n' "$brew_prefix" >>~/.bashrc
            # Repeat `exit`: a program querying the terminal may swallow one.
            for _ in $(seq 1 30); do sleep 2; echo exit; done 2>/dev/null |
                env -u UWELCOME_SHOWN -u BLUEFIN_MOTD_SHOWN -u BLUEFIN_SHELL_ENABLE_MOTD TERM=xterm-256color \
                    timeout 90 python3 -I -c '
import os, pty, sys
sys.exit(os.waitstatus_to_exitcode(pty.spawn(["bash", "-c", "exec bash -xil 2>\"$0\"", sys.argv[1]])))
' "$work/trace" >"$work/screen" 2>&1
            shell_status=${PIPESTATUS[1]}
            if [ -e "$work/bashrc" ]; then cp -p "$work/bashrc" ~/.bashrc; else rm -f ~/.bashrc; fi

            greeted=$(grep -E '^\++ (uwelcome|bluefin-cli motd( show.*)?)$' "$work/trace")
            count=$(printf '%s' "$greeted" | grep -c .)
            if [ "$shell_status" = 124 ]; then
                fail "an interactive login shell did not exit within 90 s"
            elif ! grep -Eq '^\++ bluefin-cli init bash$' "$work/trace" ||
                 ! "$brew_prefix/bin/bluefin-cli" init bash </dev/null 2>/dev/null | grep . >/dev/null; then
                fail "bluefin-cli's init did not run in an interactive login shell, so its greeting is not proven"
            elif [ "$count" = 1 ]; then
                ok "an interactive login shell with bluefin-cli's init ran exactly one greeting: $greeted"
            else
                fail "an interactive login shell greeted $count times"
                printf '%s\n' "$greeted" | sed 's/^/    | /'
            fi
            rm -rf "$work"
        elif printf '%s\n' "$log" | grep -Eq 'ohio-bluefin-cli-migrate: could not (tap|download) '; then
            echo "  warning: not proven, network: $(printf '%s\n' "$log" | grep -Eo 'could not (tap|download) [^ ]+' | head -1)"
        else
            # The CI annotation carries only FAIL lines: put Homebrew's error
            # and the hook's reason on this one.
            why=$(printf '%s\n' "$log" | grep -E '^(Error|ohio-bluefin-cli-migrate): ' | head -3 | tr '\n' ' ')
            fail "$cli_unit left bluefin-cli from ${tap:-no tap}, not tuna-os/tap: $why"
            printf '%s\n' "$log" | sed 's/^/    | /'
        fi
    fi
    if [ -n "$cli_copy" ]; then
        rm -f "$cli_copy"
        systemctl --user daemon-reload
    fi
fi
echo "${fails} failure(s)"
[ "$fails" = 0 ]
GUEST
if [ "$status" != 0 ]; then
    # Name the failed checks in a one-line GitHub annotation, which decodes %XX.
    fails=$(awk 'sub(/^ *FAIL:/, "FAIL:") { sub(/\r$/, ""); out = out sep $0; sep = "; " } END { print out }' "$LOG")
    fails=${fails:0:600}
    fails=${fails:-no FAIL line, see the log}
    echo "::error::system proof failed: ${fails//%/%25}"
    echo "OHIO_SYSTEM_PROOF_FAIL" >&2
    exit 1
fi
echo "OHIO_SYSTEM_PROOF_PASS"
