#!/usr/bin/bash
# Fails when Ohio's copy of tuna-desktop's GTK session restore patches
# (patches/gtk/0002 on) differs from the original. tuna/tuna-desktop.bst runs
# it on the pinned source, so a bump that changes them cannot build until
# Ohio's copy follows (docs/patches.md).
#
#   check-gtk-session-restore.sh <tuna-desktop patch dir> <ohio patches/gtk>
#
# tuna's NNNN-name.patch is Ohio's NNNN+1-name.patch (0001 is Ohio's own).
# The Upstream-Status paragraph Ohio's patch headers require is ignored.
set -euo pipefail
shopt -s nullglob

theirs=("${1:?}"/*.patch)
ours=("${2:?}"/*.patch)
body() { sed '/^Upstream-Status:/,/^$/d' "$1"; }
status=0

if [ "${#theirs[@]}" -eq 0 ]; then
    echo "no GTK patches in $1" >&2
    exit 1
fi
if [ "${#ours[@]}" -ne $((${#theirs[@]} + 1)) ]; then
    echo "$2 has ${#ours[@]} patches, expected ${#theirs[@]} from $1 and Ohio's 0001" >&2
    status=1
fi
for patch in "${theirs[@]}"; do
    name=${patch##*/}
    copy=$(printf '%s/%04d-%s' "$2" $((10#${name%%-*} + 1)) "${name#*-}")
    # -B: removing the paragraph can leave one blank line more or less.
    if [ ! -f "$copy" ] || ! diff -B <(body "$patch") <(body "$copy") >/dev/null; then
        echo "$copy differs from tuna-desktop's $name" >&2
        status=1
    fi
done
exit "$status"
