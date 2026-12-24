#!/usr/bin/env bash
# Build goa-daemon with Ohio's patches and run its caller filter's tests.
#
# Takes the release, its checksum and the meson options from
# elements/tuna/gnome-online-accounts.bst, applies the patch queue as
# BuildStream does, and tests which accounts a sandboxed app gets credentials
# for (goacallerfilter.c) on a private session bus with a fake /proc. Only the
# source download needs the network; set GOA_TARBALL to use a local copy.
#
# Needs dbus-daemon, gpg, gpgv and what goa-provider-test.sh needs.
#
#   just test-goa-caller-filter
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# shellcheck source=scripts/goa-patched-source.sh
. "$root/scripts/goa-patched-source.sh"

meson setup "$work/build" "$work/src" --prefix=/usr "${options[@]}"
meson compile -C "$work/build" goa-daemon test-caller-filter
# A name that matches no test fails, so the suite cannot vanish unnoticed.
meson test -C "$work/build" --no-rebuild --print-errorlogs caller-filter
