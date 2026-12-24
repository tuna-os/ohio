# shellcheck shell=bash
# Sourced by the tests of goa-daemon's caller filter. Unpacks the GNOME Online
# Accounts release that elements/tuna/gnome-online-accounts.bst names into
# $work/src and applies the patch queue as BuildStream does. Sets `options` to
# the meson options for a test build: the element's own, less the bindings and
# the documentation. GOA_TARBALL can name a local copy of the release.
#
# Needs $root, the repository, and $work, a temporary directory.
: "${root:?}" "${work:?}"

element=$root/elements/tuna/gnome-online-accounts.bst

path=$(sed -n 's/^  url: gnome_downloads://p' "$element")
sha256=$(sed -n 's/^  ref: //p' "$element")
mapfile -t options < <(sed -n 's/^    \(-D[a-z0-9_]*=[a-z]*\)$/\1/p' "$element")
if [ -z "$path" ] || [ -z "$sha256" ] || [ "${#options[@]}" -eq 0 ]; then
    echo "could not read the release and options from $element" >&2
    exit 1
fi
options+=(-Ddocumentation=false -Dintrospection=false -Dman=false -Dvapi=false)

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
