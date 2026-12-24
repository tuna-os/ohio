#!/usr/bin/env bash
# Build evolution-data-server with Ohio's patches and test where the access
# token of an OAuth mail account is sent.
#
# Takes the release and its checksum from
# elements/tuna/evolution-data-server.bst, applies the patch queue as
# BuildStream does, builds the GNOME Online Accounts module and the WebDAV
# collection backend, and runs the test 0002 adds, which brings its own fake
# servers. Only the source download needs the network; set EDS_TARBALL to use
# a local copy.
#
# Needs a C and C++ compiler, cmake, ninja, gperf, gettext, the openssl
# program, glib-networking and the development files of GLib, GNOME Online
# Accounts, ICU, json-glib, Kerberos, libical, libsecret, libsoup 3, libxml2,
# NSS, SQLite, util-linux's libuuid and zlib.
#
#   just test-eds-oauth-origins
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
element=$root/elements/tuna/evolution-data-server.bst
test=e-oauth2-origins-test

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

# The tests need neither the user interface nor the bindings.
cmake -G Ninja -S "$work/src" -B "$work/build" \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DENABLE_TESTS=ON \
    -DENABLE_GOA=ON \
    -DENABLE_CANBERRA=OFF \
    -DENABLE_EXAMPLES=OFF \
    -DENABLE_GI_DOCGEN=OFF \
    -DENABLE_GTK=OFF \
    -DENABLE_GTK4=OFF \
    -DENABLE_GTK_DOC=OFF \
    -DENABLE_INTROSPECTION=OFF \
    -DENABLE_OAUTH2_WEBKITGTK=OFF \
    -DENABLE_OAUTH2_WEBKITGTK4=OFF \
    -DENABLE_VALA_BINDINGS=OFF \
    -DENABLE_WEATHER=OFF \
    -DWITH_LIBDB=OFF \
    -DWITH_OPENLDAP=OFF \
    -DWITH_PHONENUMBER=OFF

cmake --build "$work/build" --target \
    ebackend module-gnome-online-accounts module-webdav-backend "$test"

# No match is an error, so the test cannot vanish unnoticed.
ctest --test-dir "$work/build" --output-on-failure --no-tests=error \
    --timeout 300 -R "^$test\$"
