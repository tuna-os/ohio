#!/usr/bin/env bash
# Build GNOME Online Accounts with Ohio's patches and run its sign-in tests.
#
# Takes the release, its checksum and the meson options from
# elements/tuna/gnome-online-accounts.bst, applies the patch queue as
# BuildStream does, and runs the protocol tests of the Matrix provider and of
# the OAuth mail sign-in, and the tests of the accounts that are added by one
# address, which bring their own fake servers. The OAuth mail provider is off
# in the image, so the last ones run in two builds: the image's, and one that
# has the provider. Only the source download needs the network; set
# GOA_TARBALL to use a local copy.
#
# Needs a C compiler, meson, ninja, gettext and the development files of
# GLib, D-Bus, GTK 4, libadwaita, GCR 4, json-glib, Kerberos, keyutils,
# librest, libsecret, libsoup 3 and libxml2. The goa-daemon and dialog tests
# also need dbus-run-session, gdbus, gnome-keyring-daemon, glib-networking,
# openssl and Xvfb; without them they are skipped, which is an error in CI.
#
# GOA_TEST_SHOTS=<directory> saves pictures of the dialogs there.
#
#   just test-goa-providers
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
element=$root/elements/tuna/gnome-online-accounts.bst

path=$(sed -n 's/^  url: gnome_downloads://p' "$element")
sha256=$(sed -n 's/^  ref: //p' "$element")
mapfile -t options < <(sed -n 's/^    \(-D[a-z0-9_]*=[a-z]*\)$/\1/p' "$element")
if [ -z "$path" ] || [ -z "$sha256" ] || [ "${#options[@]}" -eq 0 ]; then
    echo "could not read the release and options from $element" >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

tarball=${GOA_TARBALL:-}
if [ -z "$tarball" ]; then
    tarball=$work/goa.tar.xz
    curl -fsSL --retry 3 -o "$tarball" "https://download.gnome.org/sources/$path"
fi
echo "$sha256  $tarball" | sha256sum -c -

mkdir "$work/src"
tar -xf "$tarball" -C "$work/src" --strip-components=1
for patch in "$root"/patches/gnome-online-accounts/*.patch; do
    echo "Applying ${patch##*/}"
    patch -d "$work/src" -p1 --no-backup-if-mismatch --fuzz=0 < "$patch"
done

# The tests need neither the bindings nor the documentation.
options+=(-Ddocumentation=false -Dintrospection=false -Dman=false -Dvapi=false)

# Run a build's tests. A name that matches no test fails, so none can vanish
# unnoticed.
run_tests() {
    local build=$1
    shift
    meson test -C "$build" --print-errorlogs "$@"
    # Meson counts a skipped test as a success.
    if grep -q '"result": "SKIP"' "$build/meson-logs/testlog.json"; then
        echo "a test was skipped: install the tools named at the top of $0" >&2
        [ -z "${CI:-}" ] || exit 1
    fi
}

# What the image gets: no OAuth mail provider.
meson setup "$work/image" "$work/src" --prefix=/usr "${options[@]}"
if ! grep -qxF '#undef GOA_MAIL_OAUTH_ENABLED' "$work/image/config.h"; then
    echo "the element's options turn the OAuth mail provider on" >&2
    exit 1
fi
meson compile -C "$work/image"
run_tests "$work/image" address-plan account-group-daemon address-dialog

meson setup "$work/build" "$work/src" --prefix=/usr "${options[@]}" -Dmail_oauth=true
meson compile -C "$work/build"
run_tests "$work/build" matrix-auth mail-oauth mail-oauth-daemon \
    address-plan account-group-daemon address-dialog
