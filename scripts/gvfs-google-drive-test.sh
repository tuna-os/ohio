#!/usr/bin/env bash
# Build gvfs with the Google Drive backend (patches/gvfs) and run its tests.
#
# Takes the release, its checksum and the meson options from
# elements/tuna/gvfs-google-drive.bst, applies the patch queue as BuildStream
# does, and runs the patch's tests against a mock Drive server and a mock
# GNOME Online Accounts on a private session bus. Only the source download
# needs the network; set GVFS_TARBALL to use a local copy.
#
# Needs a C compiler, meson, ninja, gettext, dbus-daemon and the development
# files of GLib, GOA, libsoup 3, json-glib, libxml2, D-Bus and
# gsettings-desktop-schemas.
#
#   just test-gvfs-google-drive
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
element=$root/elements/tuna/gvfs-google-drive.bst

path=$(sed -n 's/^  url: gnome_downloads://p' "$element")
sha256=$(sed -n 's/^  ref: //p' "$element")
mapfile -t options < <(sed -n 's/^    \(-D[a-z0-9_]*=[a-z]*\)$/\1/p' "$element")
if [ -z "$path" ] || [ -z "$sha256" ] || [ "${#options[@]}" -eq 0 ]; then
    echo "could not read the release and options from $element" >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

tarball=${GVFS_TARBALL:-}
if [ -z "$tarball" ]; then
    tarball=$work/gvfs.tar.xz
    curl -fsSL --retry 3 -o "$tarball" "https://download.gnome.org/sources/$path"
fi
echo "$sha256  $tarball" | sha256sum -c -

mkdir "$work/src"
tar -xf "$tarball" -C "$work/src" --strip-components=1
for patch in "$root"/patches/gvfs/*.patch; do
    echo "Applying ${patch##*/}"
    patch -d "$work/src" -p1 --no-backup-if-mismatch --fuzz=0 < "$patch"
done

meson setup "$work/build" "$work/src" --prefix=/usr "${options[@]}" -Dunit_tests=true
meson compile -C "$work/build"
# A name that matches no test fails, so the suite cannot vanish unnoticed.
meson test -C "$work/build" --print-errorlogs google-drive
