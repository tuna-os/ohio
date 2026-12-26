#!/usr/bin/env bash
# Run the published Lifafa Flatpak against goa-daemon with Ohio's patches, and
# test which accounts it gets credentials for.
#
# goa-caller-filter-test.sh imitates Flatpak. Here the sandbox, its D-Bus
# proxy, the package and its signature are the real ones, with no permission
# but those the package has. The accounts and their secrets are fake, and no
# server is needed.
#
# Everything is in a temporary directory: the home directory, the session bus,
# the keyring, the Flatpak installation and the prefix goa-daemon runs from.
# The download is about 1 GB, from download.gnome.org (or GOA_TARBALL), Flathub
# and Lifafa's repository.
#
# Needs what goa-caller-filter-test.sh needs, and dbus-run-session, flatpak,
# gdbus, gnome-keyring-daemon and secret-tool. Anything missing is a failure.
#
#   just test-goa-caller-filter-flatpak
set -euo pipefail

app=org.tunaos.lifafa
repository=https://tuna-os.github.io/lifafa/repo/
goa=org.gnome.OnlineAccounts
accounts=/org/gnome/OnlineAccounts/Accounts

fail() {
    echo "FAIL: $*" >&2
    if [ -f "$work/goa-daemon.log" ]; then
        echo "--- goa-daemon" >&2
        cat "$work/goa-daemon.log" >&2
    fi
    exit 1
}

# ----------------------------------------------------------------------------
# On the private session bus

# D-Bus calls to goa-daemon, from this process and from inside Lifafa's sandbox.
host() {
    timeout 60 gdbus call --session --timeout 30 --dest "$goa" "$@"
}
sandbox() {
    timeout 120 flatpak run --user --command=gdbus "$app" call --session --timeout 30 --dest "$goa" "$@"
}

# Each account's call for its credential.
credential() {
    local from=$1 account=$2
    case $account in
        mail) "$from" --object-path "$accounts/account_mail" --method "$goa.PasswordBased.GetPassword" imap-password ;;
        dav) "$from" --object-path "$accounts/account_dav" --method "$goa.PasswordBased.GetPassword" password ;;
        chat) "$from" --object-path "$accounts/account_chat" --method "$goa.OAuth2Based.GetAccessToken" ;;
    esac
}

expect_credential() {
    local from=$1 account=$2 out
    out=$(credential "$from" "$account" 2>&1) || fail "$from, $account account: $out"
    [[ $out == *"'fake-$account-secret'"* ]] || fail "$from, $account account: wrong answer: $out"
    echo "ok: $from gets the credential of the $account account"
}

# Flatpak's proxy has an AccessDenied of its own, so the message and
# goa-daemon's log have to show that the filter identified and refused Lifafa.
expect_refusal() {
    local account=$1 reason=$2 out
    : > "$work/goa-daemon.log"
    if out=$(credential sandbox "$account" 2>&1); then
        fail "sandbox, $account account: not refused: $out"
    fi
    [[ $out != *"fake-$account-secret"* ]] || fail "sandbox, $account account: the error has the credential"
    [[ $out == *"org.freedesktop.DBus.Error.AccessDenied: $app may not have the credentials of this account"* ]] ||
        fail "sandbox, $account account: not the filter's refusal: $out"
    grep -q "Refused $app the credentials of account_$account: $reason\$" "$work/goa-daemon.log" ||
        fail "sandbox, $account account: goa-daemon did not log the refusal for: $reason"
    echo "ok: sandbox is refused the credential of the $account account: $reason"
}

expect_property() {
    local account=$1 interface=$2 property=$3 value=$4 out
    out=$(sandbox --object-path "$accounts/account_$account" \
        --method org.freedesktop.DBus.Properties.Get "$goa.$interface" "$property" 2>&1) ||
        fail "sandbox, $interface.$property of the $account account: $out"
    [[ $out == *"<'$value'>"* ]] || fail "sandbox, $interface.$property of the $account account: $out"
    echo "ok: sandbox reads $interface.$property of the $account account"
}

store_secret() {
    printf '%s' "$2" | secret-tool store --label="fake GOA credentials" goa-identity "$1"
}

run_tests() {
    local prefix=$work/prefix account

    # Only an unlocked keyring can answer without a prompt.
    printf test | gnome-keyring-daemon --foreground --unlock --components=secrets \
        > "$work/keyring.log" 2>&1 &
    trap 'kill $(jobs -p) 2> /dev/null || true' EXIT
    gdbus wait --session --timeout 30 org.freedesktop.secrets || fail "no keyring: $(cat "$work/keyring.log")"
    store_secret imap_smtp:gen0:account_mail "{'imap-password': <'fake-mail-secret'>, 'smtp-password': <'fake-mail-secret'>}"
    store_secret owncloud:gen0:account_dav "{'password': <'fake-dav-secret'>}"
    # Without an expiry, the token is handed out as it is.
    store_secret matrix:gen0:account_chat "{'access_token': <'fake-chat-secret'>}"

    # Port 1 has no server: nothing here depends on one.
    mkdir -p "$XDG_CONFIG_HOME/goa-1.0"
    cat > "$XDG_CONFIG_HOME/goa-1.0/accounts.conf" << 'EOF'
[Account account_mail]
Provider=imap_smtp
Identity=alice@example.org
PresentationIdentity=alice@example.org
Enabled=true
EmailAddress=alice@example.org
Name=Alice
ImapHost=127.0.0.1:1
ImapUserName=alice
ImapUseSsl=true
SmtpHost=127.0.0.1:1
SmtpUseAuth=true
SmtpUserName=alice
SmtpAuthPlain=true
SmtpUseSsl=true

[Account account_dav]
Provider=owncloud
Identity=alice
PresentationIdentity=alice@127.0.0.1
Uri=https://127.0.0.1:1/remote.php/webdav/
CalendarEnabled=true
CalDavUri=https://127.0.0.1:1/remote.php/caldav/
ContactsEnabled=true
CardDavUri=https://127.0.0.1:1/remote.php/carddav/
FilesEnabled=false

[Account account_chat]
Provider=matrix
Identity=@alice:example.org
PresentationIdentity=@alice:example.org
HomeserverUrl=https://127.0.0.1:1
DeviceId=FAKE
ClientId=fake
ChatEnabled=true
EOF

    # Appended to, because expect_refusal empties the log.
    LD_LIBRARY_PATH=$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH} \
        XDG_DATA_DIRS=$prefix/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share} \
        GSETTINGS_BACKEND=memory \
        "$prefix/libexec/goa-daemon" --replace >> "$work/goa-daemon.log" 2>&1 &
    local daemon=$!
    gdbus wait --session --timeout 30 "$goa" || fail "goa-daemon did not start"

    # The fake accounts are what the names say.
    expect_property mail Mail EmailAddress alice@example.org
    expect_property dav Calendar Uri https://alice@127.0.0.1:1/remote.php/caldav/
    expect_property dav Contacts Uri https://alice@127.0.0.1:1/remote.php/carddav/
    expect_property chat Account ProviderType matrix
    local chat
    chat=$(host --object-path "$accounts/account_chat" --method org.freedesktop.DBus.Introspectable.Introspect)
    [[ $chat == *"$goa.Chat"* ]] || fail "the chat account has no chat: $chat"
    [[ ! $chat =~ $goa\.(Mail|Calendar|Contacts)\" ]] || fail "the chat account has more than chat: $chat"

    for account in mail dav chat; do
        expect_credential host "$account"
    done

    expect_credential sandbox mail
    expect_credential sandbox dav
    if grep -F Refused "$work/goa-daemon.log"; then
        fail "goa-daemon logged a refusal of a call it answered"
    fi
    expect_refusal chat "it has no grant for the features of this account"

    # An administrator's empty file takes the shipped grant away.
    mkdir -p "$prefix/etc/goa-1.0/sandbox-grants.d"
    : > "$prefix/etc/goa-1.0/sandbox-grants.d/$app.conf"
    for account in mail dav chat; do
        expect_refusal "$account" "it has no grant"
        expect_credential host "$account"
    done

    # The answers were this daemon's.
    kill -0 "$daemon" 2> /dev/null || fail "goa-daemon exited"
}

if [ "${1:-}" = --on-private-bus ]; then
    work=$2
    run_tests
    echo "All passed."
    exit 0
fi

# ----------------------------------------------------------------------------

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

for tool in dbus-run-session flatpak gdbus gnome-keyring-daemon gpgv secret-tool; do
    if ! command -v "$tool" > /dev/null; then
        echo "$tool is not installed" >&2
        exit 1
    fi
done

work=$(mktemp -d)
# A portal of the private bus can still have a mount there; not a test failure.
trap 'rm -rf "$work" || true' EXIT

# shellcheck source=scripts/goa-patched-source.sh
. "$root/scripts/goa-patched-source.sh"

# In this prefix, goa-daemon reads the grants from share and etc below it.
meson setup "$work/build" "$work/src" --prefix="$work/prefix" --libdir=lib "${options[@]}"
meson compile -C "$work/build"
meson install -C "$work/build" --no-rebuild --quiet

export HOME=$work/home LC_ALL=C.UTF-8
export XDG_CONFIG_HOME=$HOME/.config XDG_DATA_HOME=$HOME/.local/share XDG_CACHE_HOME=$HOME/.cache
export XDG_RUNTIME_DIR=$work/run
export FLATPAK_SYSTEM_DIR=$work/flatpak-system FLATPAK_CONFIG_DIR=$work/flatpak-etc
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME"
mkdir -m 0700 "$XDG_RUNTIME_DIR"
unset FLATPAK_USER_DIR DBUS_SESSION_BUS_ADDRESS DISPLAY WAYLAND_DISPLAY

# Flatpak checks every download against these keys. For Lifafa it is the key
# in the shipped grant.
grant=$work/prefix/share/goa-1.0/sandbox-grants.d/$app.conf
sed -n 's/^GPGKey=//p' "$grant" | base64 -d > "$work/lifafa.gpg"
flatpak remote-add --user --gpg-import="$work/lifafa.gpg" lifafa "$repository"
flatpak remote-add --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo
# Without translations and graphics drivers, which gdbus does not need.
flatpak install --user --noninteractive --no-related lifafa "$app"

dbus-run-session -- "$root/scripts/goa-caller-filter-flatpak-test.sh" --on-private-bus "$work"
