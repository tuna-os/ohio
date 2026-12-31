#!/bin/bash
# dracut provides dracutsysrootdir and initdir.
# shellcheck disable=SC2154
# Dracut module: give the live initramfs the installed system's Plymouth
# theme instead of the text theme.
#
# The stock 50plymouth module in --no-hostonly mode installs only the text and
# details themes. This module runs later (priority 96 > 50) and:
#   1. installs the theme named in plymouthd.defaults (Ohio's own, `ohio`)
#      plus spinner, whose images bgrt (the previous theme, still in older
#      payloads) uses through ImageDir=.../spinner;
#   2. points default.plymouth at that theme.
# The theme files and plymouthd.defaults come from the Ohio image itself
# (ohio/Containerfile, stage 2), so the live splash matches an installed
# system.

check() {
    return 0
}

depends() {
    echo plymouth
    return 0
}

install() {
    local themes="/usr/share/plymouth/themes" theme="" dir f
    if [[ -f "$dracutsysrootdir/usr/share/plymouth/plymouthd.defaults" ]]; then
        theme=$(sed -n 's/^Theme=//p' "$dracutsysrootdir/usr/share/plymouth/plymouthd.defaults" | head -1)
    fi
    [[ -n "$theme" ]] || theme=bgrt
    for dir in "$theme" spinner; do
        [[ -d "$dracutsysrootdir$themes/$dir" ]] || continue
        for f in "$dracutsysrootdir$themes/$dir"/*; do
            [[ -f "$f" ]] || continue
            inst "${f#"$dracutsysrootdir"}"
        done
    done
    if [[ -f "$dracutsysrootdir$themes/$theme/$theme.plymouth" ]]; then
        rm -f "${initdir}$themes/default.plymouth"
        ln -sf "$theme/$theme.plymouth" "${initdir}$themes/default.plymouth"
    fi
    # Say on the splash that a live boot is slow. Only Ohio's own theme is a
    # script this can be added to. The copy in the initramfs is changed, never
    # the theme of the system that gets installed.
    if [[ -f "${initdir}$themes/ohio/ohio.script" ]]; then
        # shellcheck disable=SC2154  # dracut provides moddir.
        cat "$moddir/live-notice.script" >>"${initdir}$themes/ohio/ohio.script"
        cp "$moddir/live-notice.png" "${initdir}$themes/ohio/live-notice.png"
    fi
}
