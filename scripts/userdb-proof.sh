#!/usr/bin/bash
# Opt-in userdb proof (#306) on the installed system that plain-test-qemu left
# running. A userdb-only user in tuna-auth's UID range
# (2,000,300,000-2,000,499,999) is served from a static systemd userdb drop-in
# in /run/userdb/, the same path tuna-userdb's io.systemd.UserDatabase records
# take. No tuna-auth code is installed. It checks that:
#
#   (1) nss-systemd resolves the user by name and by UID, and userdbctl shows it;
#   (2) accounts-daemon handles FindUserByName and CacheUser, and
#       ListCachedUsers lists the user afterwards;
#   (3) as a proxy for GNOME Settings -> Users and the greeter, the user's
#       SystemAccount is false and ListCachedUsers (what both read) has it;
#   (4) it logs UID_MIN/UID_MAX from /etc/login.defs, the disposition systemd
#       reports and whether accountsservice classifies the user as human. A
#       FAIL there is the finding, not a script bug.
#
# The drop-in and the accountsservice cache entry are removed at the end.
#
#   userdb-proof.sh <ssh_port> <user> <password> <log>
#
# Needs sshpass on the host; the user has passwordless sudo
# (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}; LOG=${4:?}
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$(dirname "$LOG")"

for _ in $(seq 1 60); do
    "${SSH[@]}" true 2>/dev/null && break
    sleep 5
done

"${SSH[@]}" bash -s >"$LOG" 2>&1 <<'GUEST' && status=0 || status=$?
set -uo pipefail
NAME=tunauserdbproof
ID=2000300000
DIR=/run/userdb
fails=0
ok() { echo "  ok: PASS $*"; }
fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }
cleanup() {
    sudo -n rm -f "$DIR/$NAME.user" "$DIR/$NAME.group" "$DIR/$NAME.user-privileged"
    sudo -n rm -f "/var/lib/AccountsService/users/$NAME"
    sudo -n systemctl try-restart systemd-userdbd.service accounts-daemon.service >/dev/null 2>&1 || true
}
trap cleanup EXIT
accounts() { sudo -n busctl --json=short call org.freedesktop.Accounts "$@"; }

echo "Set up the userdb drop-in"
sudo -n install -d -m 0755 "$DIR"
sudo -n tee "$DIR/$NAME.user" >/dev/null <<JSON
{"userName":"$NAME","uid":$ID,"gid":$ID,"realName":"Userdb Proof","homeDirectory":"/home/$NAME","shell":"/bin/bash","disposition":"regular","locked":true}
JSON
sudo -n tee "$DIR/$NAME.group" >/dev/null <<JSON
{"groupName":"$NAME","gid":$ID,"disposition":"regular"}
JSON
sudo -n chmod 0644 "$DIR/$NAME.user" "$DIR/$NAME.group"
sudo -n systemctl start systemd-userdbd.socket systemd-userdbd.service 2>&1 | sed 's/^/    | /'
if systemctl is-active --quiet systemd-userdbd.socket systemd-userdbd.service; then
    ok "systemd-userdbd is serving"
else
    fail "systemd-userdbd is not active"
fi
grep -E '^passwd:' /etc/nsswitch.conf | sed 's/^/    | /'

echo "(1) nss-systemd"
getent passwd "$NAME" | sed 's/^/    | /'
getent passwd "$NAME" >/dev/null && ok "getent passwd $NAME" || fail "getent passwd $NAME does not resolve"
getent passwd "$ID" >/dev/null && ok "getent passwd $ID" || fail "getent passwd $ID does not resolve"
if userdbctl user "$NAME" 2>&1 | tee /tmp/userdbctl.out | sed 's/^/    | /' | grep -q . &&
   grep -q "$NAME" /tmp/userdbctl.out; then
    ok "userdbctl user $NAME shows the record"
else
    fail "userdbctl user $NAME does not show the record"
fi

echo "(2) accounts-daemon"
sudo -n systemctl restart accounts-daemon.service
path=""
for _ in $(seq 1 10); do
    out=$(accounts /org/freedesktop/Accounts org.freedesktop.Accounts FindUserByName s "$NAME" 2>&1) && break
    sleep 1
done
echo "    | $out"
path=$(printf '%s' "$out" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0])' 2>/dev/null || true)
case "$path" in
    /org/freedesktop/Accounts/User*) ok "FindUserByName returned $path" ;;
    *) fail "FindUserByName returned no object path" ;;
esac
if out=$(accounts /org/freedesktop/Accounts org.freedesktop.Accounts CacheUser s "$NAME" 2>&1); then
    ok "CacheUser succeeded: $out"
    cpath=$(printf '%s' "$out" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0])' 2>/dev/null || true)
    [ -n "$cpath" ] && path=$cpath
else
    fail "CacheUser failed: $out"
fi
listed=$(accounts /org/freedesktop/Accounts org.freedesktop.Accounts ListCachedUsers 2>&1)
echo "    | $listed"
if [ -n "$path" ] && printf '%s' "$listed" | grep -q "\"$path\""; then
    ok "ListCachedUsers includes $path"
else
    fail "ListCachedUsers does not include the user"
fi

echo "(3) Settings and greeter visibility (proxy)"
prop() { sudo -n busctl --json=short get-property org.freedesktop.Accounts "$path" org.freedesktop.Accounts.User "$1" 2>&1; }
if [ -n "$path" ]; then
    sysacct=$(prop SystemAccount); echo "    | SystemAccount: $sysacct"
    case "$sysacct" in
        *'"data":false'*) ok "SystemAccount is false" ;;
        *) fail "SystemAccount is not false" ;;
    esac
    echo "    | UserName: $(prop UserName)  Uid: $(prop Uid)  Locked: $(prop Locked)"
else
    fail "no user object to inspect"
fi
echo "    (the GUI half, Settings -> Users and the greeter, is not covered here)"

echo "(4) UID limits and classification"
grep -E '^[[:space:]]*(UID_MIN|UID_MAX|SYS_UID_MIN|SYS_UID_MAX)' /etc/login.defs | sed 's/^/    | /'
ls /usr/etc/login.defs /etc/login.defs 2>/dev/null | sed 's/^/    | file: /'
umin=$(awk '$1=="UID_MIN"{print $2}' /etc/login.defs); umax=$(awk '$1=="UID_MAX"{print $2}' /etc/login.defs)
echo "    | UID_MIN=${umin:-unset} UID_MAX=${umax:-unset} (uid under test: $ID)"
disp=$(userdbctl user "$NAME" 2>/dev/null | sed -n 's/^ *Disposition: *//p')
echo "    | systemd disposition: ${disp:-unknown}"
[ "$disp" = regular ] && ok "systemd reports disposition regular" || fail "systemd reports disposition '${disp:-unknown}'"
if [ -n "$umax" ] && [ "$ID" -gt "$umax" ]; then
    echo "    | note: $ID is above UID_MAX=$umax; accountsservice's UID range check may treat it as non-human"
fi
human=$(sudo -n busctl --json=short get-property org.freedesktop.Accounts "$path" org.freedesktop.Accounts.User IsHuman 2>/dev/null || true)
if [ -z "$human" ]; then
    # accountsservice has no IsHuman property; SystemAccount is its classification.
    echo "    | accountsservice classification: SystemAccount=${sysacct:-unknown} (human when false)"
    case "${sysacct:-}" in
        *'"data":false'*) ok "accountsservice classifies $NAME as human" ;;
        *) fail "accountsservice does not classify $NAME as human" ;;
    esac
else
    echo "    | IsHuman: $human"
fi

echo "${fails} failure(s)"
[ "$fails" = 0 ]
GUEST
cat "$LOG"
if [ "$status" != 0 ]; then
    echo "OHIO_USERDB_PROOF_FAIL" >&2
    exit 1
fi
echo "OHIO_USERDB_PROOF_PASS"
