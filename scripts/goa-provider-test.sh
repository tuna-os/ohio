#!/usr/bin/env bash
# Build GNOME Online Accounts with Ohio's patches and run its sign-in tests.
#
# Takes the release, its checksum and the meson options from
# elements/tuna/gnome-online-accounts.bst, applies the patch queue as
# BuildStream does, and runs the protocol tests of the Matrix provider, of the
# OAuth mail sign-in and of the iCloud provider, which bring their own fake
# servers, of discovery from an address, which also brings a fake DNS resolver
# (and needs glib-networking), of the Tuta helper's client and provider, which
# bring a fake helper (and need python3), of the account group's logic and of
# the presets of its add flows, of the real providers' dialogs with a preset,
# against fake servers and a fake goa-daemon, of goa-daemon's Nextcloud and
# Group handling against a fake server, and of which sandboxed apps may use an
# account, which with the Tuta provider on covers its mail (and needs gpg).
# The OAuth mail, iCloud and Tuta providers are off in the image; they are on
# here, for their goa-daemon tests and for the dialog tests. The tests of
# discovery and of the account group also run without them. Only the source
# download needs the network; set GOA_TARBALL to use a local copy.
#
# Needs a C compiler, meson, ninja, gettext and the development files of
# GLib, D-Bus, GTK 4, libadwaita, GCR 4, json-glib, Kerberos, keyutils,
# librest, libsecret, libsoup 3 and libxml2. The goa-daemon test also needs
# dbus-run-session, gdbus and gnome-keyring-daemon, and the Tuta dialog test
# xvfb-run too; the preset dialog test needs dbus-daemon and xvfb-run. Without
# them they are skipped, which is an error in CI.
#
#   just test-goa-providers
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
element=$root/elements/tuna/gnome-online-accounts.bst

path=$(sed -n 's/^  url: gnome_downloads://p' "$element")
sha256=$(sed -n 's/^  ref: //p' "$element")
# The element's options for the image: its default meson-local, with the
# defaults of the variables in it. An option left out would build with meson's
# default, so every line must be readable.
goa_icloud=$(sed -n "s/^  goa-icloud: '\([a-z]*\)'$/\1/p" "$element")
mapfile -t options < <(sed -n '/^  meson-local: >-$/,/^  [^ ]/s/^    //p' "$element" |
    sed "s/%{goa-icloud}/$goa_icloud/")
for option in "${options[@]}"; do
    if ! [[ $option =~ ^-D[a-z0-9_]+=[a-z]+$ ]]; then
        echo "cannot read the meson option '$option' in $element" >&2
        exit 1
    fi
done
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

# What the image gets: no OAuth mail, iCloud or Tuta provider.
meson setup "$work/image" "$work/src" --prefix=/usr "${options[@]}"
if ! grep -qxF '#undef GOA_MAIL_OAUTH_ENABLED' "$work/image/config.h"; then
    echo "the element's options turn the OAuth mail provider on" >&2
    exit 1
fi
if ! grep -qxF '#undef GOA_ICLOUD_ENABLED' "$work/image/config.h"; then
    echo "the element's options turn the iCloud provider on" >&2
    exit 1
fi
if ! grep -qxF '#undef GOA_TUTA_ENABLED' "$work/image/config.h"; then
    echo "the element's options turn the Tuta provider on" >&2
    exit 1
fi

# The tests of discovery and of the account group, without those providers.
meson compile -C "$work/image" test-discovery test-account-group
meson test -C "$work/image" --no-rebuild --print-errorlogs discovery account-group

# The Tuta helper is the fake one: the tests must not reach Tuta. Their goa.conf
# cases write to the build's sysconfdir, so it has one of its own.
meson setup "$work/build" "$work/src" --prefix=/usr "${options[@]}" -Dmail_oauth=true -Dicloud=true \
    --sysconfdir="$work/etc" \
    -Dtuta=true -Dtuta_helper="$work/src/src/goabackend/test-tuta-helper.py"
meson compile -C "$work/build"
# A name that matches no test fails, so none can vanish unnoticed.
meson test -C "$work/build" --print-errorlogs discovery matrix-auth icloud icloud-daemon mail-oauth mail-oauth-daemon tuta-helper tuta-daemon tuta-dialog account-group account-preset preset-dialog nextcloud-remove caller-filter

# Meson counts a skipped test as a success.
if grep -q '"result": "SKIP"' "$work/build/meson-logs/testlog.json"; then
    echo "a test was skipped: install dbus-daemon, dbus-run-session, gdbus, gnome-keyring-daemon and xvfb-run" >&2
    [ -z "${CI:-}" ] || exit 1
fi
