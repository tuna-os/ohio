#!/usr/bin/env bash
# Build evolution-data-server's mail parts with Ohio's patches and run the
# tests of the SASL OAUTHBEARER mechanism.
#
# Takes the release and its checksum from
# elements/tuna/evolution-data-server.bst, applies the patch queue as
# BuildStream does, and runs the tests the patches add: the mechanism against
# fake IMAP and SMTP servers, and which GNOME Online Accounts providers use
# it. Only the source download needs the network; set EDS_TARBALL to use a
# local copy.
#
# Needs a C and C++ compiler, cmake, ninja, gettext, gperf, openssl,
# glib-networking and the development files of GLib, GNOME Online Accounts,
# ICU, json-glib, libical, libsecret, libsoup 3, libuuid, libxml2, NSS,
# SQLite and zlib.
#
#   just test-eds-mail-oauth
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
element=$root/elements/tuna/evolution-data-server.bst

path=$(sed -n 's/^  url: gnome_downloads://p' "$element")
sha256=$(sed -n 's/^  ref: //p' "$element")
if [ -z "$path" ] || [ -z "$sha256" ]; then
    echo "could not read the release from $element" >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

tarball=${EDS_TARBALL:-}
if [ -z "$tarball" ]; then
    tarball=$work/eds.tar.xz
    curl -fsSL --retry 3 -o "$tarball" "https://download.gnome.org/sources/$path"
fi
echo "$sha256  $tarball" | sha256sum -c -

mkdir "$work/src"
tar -xf "$tarball" -C "$work/src" --strip-components=1
for patch in "$root"/patches/evolution-data-server/*.patch; do
    echo "Applying ${patch##*/}"
    patch -d "$work/src" -p1 --no-backup-if-mismatch --fuzz=0 < "$patch"
done

# The tests need no user interface, calendar extras or bindings.
cmake -S "$work/src" -B "$work/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Debug \
    -DENABLE_GOA=ON \
    -DENABLE_TESTS=ON \
    -DENABLE_CANBERRA=OFF \
    -DENABLE_EXAMPLES=OFF \
    -DENABLE_GTK=OFF \
    -DENABLE_GTK4=OFF \
    -DENABLE_INTROSPECTION=OFF \
    -DENABLE_VALA_BINDINGS=OFF \
    -DENABLE_WEATHER=OFF \
    -DWITH_KRB5=OFF \
    -DWITH_LIBDB=OFF \
    -DWITH_OPENLDAP=OFF
cmake --build "$work/build" --target data-files camelimapx camelsmtp \
    module-gnome-online-accounts test-camel-sasl-oauthbearer test-goa-mail-auth

# One run per name, so that a test which vanished fails.
for name in test-camel-sasl-oauthbearer test-goa-mail-auth; do
    ctest --test-dir "$work/build" --verbose --no-tests=error -R "^$name\$" | tee "$work/$name.log"
    # CTest counts a skipped GLib test as a success.
    if grep -q '# SKIP' "$work/$name.log"; then
        echo "a test was skipped: install openssl" >&2
        [ -z "${CI:-}" ] || exit 1
    fi
done
