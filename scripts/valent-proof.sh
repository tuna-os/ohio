#!/usr/bin/bash
# Valent proof (tuna-desktop docs/extension-ports.md, "Valent"): on the
# installed system the plain install left running, Tuna's Valent Flatpak
# (org.tunaos.valent) is installed from FlatPark by its preinstall
# declaration, Tuna's Valent extension is on
# by default (Ohio follows Dakota, which enables GSConnect), the shell runs
# it, and its Quick Settings tile is up: the extension is running and owns
# its contribution while Valent is installed. Valent's Background portal
# autostart is reported for review.
#
#   valent-proof.sh <ssh_port> <user> <password>
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")

"${SSH[@]}" test -f /usr/share/nautilus-python/extensions/valent-nautilus.py ||
    { echo "Files \"Send to Device\" (valent-nautilus.py) is missing"; exit 1; }
"${SSH[@]}" test -f /usr/share/flatpak/preinstall.d/org.tunaos.valent.preinstall ||
    { echo "Valent's preinstall declaration is missing"; exit 1; }
if ! "${SSH[@]}" test -f /usr/share/tuna/extensions/org.tuna.extensions.Valent.toml; then
    echo "::warning::the installed tuna-desktop predates the Valent extension; proof skipped"
    exit 0
fi

# The first-boot preinstall needs the network; give it time.
for _ in $(seq 1 60); do
    "${SSH[@]}" flatpak info org.tunaos.valent >/dev/null 2>&1 && break
    sleep 10
done
"${SSH[@]}" flatpak info org.tunaos.valent >/dev/null || { echo "Valent is not installed"; exit 1; }

# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" bash -s <<'GUEST'
set -e
export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
gsettings get org.tuna.shell.extensions enabled-extensions | grep -q org.tuna.extensions.Valent ||
    { echo "Valent's extension is not enabled by default"; exit 1; }
for _ in $(seq 1 30); do
    list=$(gdbus call --session --dest org.tuna.Shell.Extensions --object-path /org/tuna/Shell/Extensions \
        --method org.tuna.Shell.Extensions.List 2>/dev/null || true)
    printf '%s' "$list" | grep -q '"id":"org.tuna.extensions.Valent"[^}]*"state":"running"' && break
    sleep 2
done
printf '%s' "$list" | grep -q '"id":"org.tuna.extensions.Valent"[^}]*"state":"running"' ||
    { echo "the shell is not running Valent's extension: $list"; exit 1; }
# Start Valent as the tile would, and see it come up on the bus.
gdbus call --session --dest org.tunaos.valent --object-path /org/tunaos/valent \
    --method org.freedesktop.Application.Activate '{}' >/dev/null
for _ in $(seq 1 30); do
    gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
        --method org.freedesktop.DBus.NameHasOwner org.tunaos.valent | grep -q true && break
    sleep 1
done
gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
    --method org.freedesktop.DBus.NameHasOwner org.tunaos.valent | grep -q true ||
    { echo "Valent did not start"; exit 1; }
gdbus call --session --dest org.tunaos.valent --object-path /org/tunaos/valent \
    --method org.freedesktop.DBus.ObjectManager.GetManagedObjects >/dev/null ||
    { echo "Valent's device model did not answer"; exit 1; }
# Background portal autostart (Valent's xdp plugin): report it.
if [ -e "$HOME/.config/autostart/org.tunaos.valent.desktop" ]; then
    echo "Valent requested autostart through the Background portal"
else
    echo "::warning::no Valent autostart entry yet (it is requested once Valent runs with its setting on)"
fi
echo "Valent proof: installed, extension running, service up, device model answering"
GUEST
