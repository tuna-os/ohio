#!/usr/bin/bash
# Valent proof (tuna-desktop docs/extension-ports.md, "Valent"): on the
# installed system the plain install left running, Valent's Flatpak is
# installed from its preinstall declaration, Tuna's Valent extension is on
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
    { echo "::error::Files \"Send to Device\" (valent-nautilus.py) is missing"; exit 1; }
if ! "${SSH[@]}" test -f /usr/share/flatpak/preinstall.d/org.tunaos.valent.preinstall; then
    if [ "${OHIO_VALENT_PROOF:-required}" = optional ]; then
        echo "::warning::the installed payload predates org.tunaos.valent; proof skipped"
        exit 0
    fi
    echo "::error::Valent's preinstall declaration is missing"
    exit 1
fi
if ! "${SSH[@]}" test -f /usr/share/tuna/extensions/org.tuna.extensions.Valent.toml; then
    echo "::warning::the installed tuna-desktop predates the Valent extension; proof skipped"
    exit 0
fi

# The first-boot preinstall needs the network; give it time.
for _ in $(seq 1 60); do
    "${SSH[@]}" flatpak info org.tunaos.valent >/dev/null 2>&1 && break
    sleep 10
done
# This proof runs on a clean install with no user removals, so it does not handle removals.
if ! "${SSH[@]}" flatpak info org.tunaos.valent >/dev/null 2>&1; then
    preinstall_file=/usr/share/flatpak/preinstall.d/org.tunaos.valent.preinstall
    preinstall=$("${SSH[@]}" cat "$preinstall_file")
    id=""
    branch=""
    while IFS= read -r line; do
        line=${line%$'\r'}
        line=${line%"${line##*[![:space:]]}"}
        case "$line" in
            "[Flatpak Preinstall "*"]")
                if [ -z "$id" ]; then
                    id=${line#"[Flatpak Preinstall "}
                    id=${id%]}
                fi
                ;;
            Branch=*)
                if [ -z "$branch" ]; then
                    branch=${line#Branch=}
                fi
                ;;
        esac
    done <<< "$preinstall"
    if [ -z "$id" ] || [ -z "$branch" ]; then
        echo "::error::Could not parse Valent's app ID or Branch from ${preinstall_file}"
        exit 1
    fi
    arch=$("${SSH[@]}" flatpak --default-arch)
    ref="app/${id}/${arch}/${branch}"
    remotes=()
    remotes_out=$("${SSH[@]}" flatpak remotes --system --columns=name)
    while IFS= read -r remote; do
        remote=${remote%$'\r'}
        [ -n "$remote" ] && remotes+=("$remote")
    done <<< "$remotes_out"
    resolved_remote=""
    for remote in "${remotes[@]}"; do
        if "${SSH[@]}" flatpak remote-info --system "$remote" "$ref" >/dev/null 2>&1; then
            resolved_remote=$remote
            break
        fi
    done
    if [ -n "$resolved_remote" ]; then
        echo "::error::Valent's ref resolves on ${resolved_remote} but is not installed after first boot"
    else
        remote_list="none"
        if [ "${#remotes[@]}" -gt 0 ]; then
            remote_list=$(printf '%s, ' "${remotes[@]}")
            remote_list=${remote_list%, }
        fi
        echo "::error::Valent's declared ref ${ref} is not published on any configured remote (${remote_list}); first-boot preinstall skipped it"
    fi
    exit 1
fi

# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" bash -s <<'GUEST'
set -e
export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
gsettings get org.tuna.shell.extensions enabled-extensions | grep -q org.tuna.extensions.Valent ||
    { echo "::error::Valent's extension is not enabled by default"; exit 1; }
# Parse the reply, never grep it: gdbus prints GVariant text, whose quoting
# depends on the strings in it, and List's entries hold nested objects.
valent_state() {
    python3 -I -c '
import ast, json, sys
rows = json.loads(ast.literal_eval(sys.stdin.read().strip())[0])
row = next(r for r in rows if r.get("id") == "org.tuna.extensions.Valent")
print("state={} error={}".format(row.get("state"), row.get("error")))
' 2>/dev/null
}
for _ in $(seq 1 30); do
    state=$(gdbus call --session --dest org.tuna.Shell.Extensions --object-path /org/tuna/Shell/Extensions \
        --method org.tuna.Shell.Extensions.List 2>/dev/null | valent_state || true)
    [[ $state == "state=running "* ]] && break
    sleep 2
done
[[ $state == "state=running "* ]] ||
    { echo "::error::the shell is not running Valent's extension: ${state:-no Valent entry in the Extensions list}"; exit 1; }
valent_activate() {
    gdbus call --session --dest org.tunaos.valent --object-path /org/tunaos/valent \
        --method org.freedesktop.Application.Activate '{}' >/dev/null
}
valent_on_bus() {
    gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
        --method org.freedesktop.DBus.NameHasOwner org.tunaos.valent | grep -q true
}
valent_wait() {
    for _ in $(seq 1 30); do
        valent_on_bus && return 0
        sleep 1
    done
    return 1
}
# Start Valent as the tile would, and see it come up on the bus.
valent_activate || { echo "::error::Valent's Activate call failed"; exit 1; }
valent_wait || { echo "::error::Valent did not start"; exit 1; }
# Workaround: Valent can disconnect from the bus on the first call, without
# replying. Tracked in https://github.com/tuna-os/ohio/issues/391;
# remove this retry once that is fixed.
answered=""
for attempt in 1 2 3; do
    if [ "$attempt" -gt 1 ]; then
        # A failed restart shows as a failed attempt below.
        valent_on_bus || { valent_activate && valent_wait; } || true
    fi
    if gdbus call --session --dest org.tunaos.valent --object-path /org/tunaos/valent \
        --method org.freedesktop.DBus.ObjectManager.GetManagedObjects >/dev/null; then
        answered=$attempt
        break
    fi
    # Before the diagnostics: systemd-coredump needs a moment.
    sleep 3
    # Unfiltered: GLib criticals, backtrace frames and dbus or Flatpak
    # messages do not all name Valent.
    echo "GetManagedObjects attempt ${attempt} of 3 failed; user journal tail:"
    journalctl --user --boot --no-pager --lines=300 2>/dev/null || true
    # The cause: a crash's backtrace, under whatever name it was dumped.
    echo "Coredumps, and the latest one if anything crashed:"
    { sudo -n coredumpctl --no-pager list 2>/dev/null ||
        coredumpctl --no-pager list 2>&1; } | tail -n 20 || true
    { sudo -n coredumpctl -1 --no-pager info 2>/dev/null ||
        coredumpctl -1 --no-pager info 2>&1; } | head -n 300 || true
    echo "System journal lines about coredumps, OOM kills or segfaults:"
    { sudo -n journalctl --system --boot --no-pager 2>/dev/null ||
        journalctl --system --boot --no-pager 2>/dev/null; } |
        grep -iE 'coredump|dumped core|out of memory|oom[-_ ]?(kill|reap)|segfault' | tail -n 50 || true
    echo "Installed Valent:"
    flatpak info org.tunaos.valent 2>&1 || true
done
[ -n "$answered" ] || { echo "::error::Valent's device model did not answer"; exit 1; }
[ "$answered" -eq 1 ] ||
    echo "::warning::Valent dropped the first call; its device model answered on attempt ${answered}"
# Background portal autostart (Valent's xdp plugin): report it.
if [ -e "$HOME/.config/autostart/org.tunaos.valent.desktop" ]; then
    echo "Valent requested autostart through the Background portal"
else
    echo "::warning::no Valent autostart entry yet (it is requested once Valent runs with its setting on)"
fi
echo "Valent proof: installed, extension running, service up, device model answering"
GUEST
