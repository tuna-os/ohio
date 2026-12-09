#!/bin/sh
# Bazaar hook for Ohio (patches/common/0009-bazaar-tuna-extensions-hook.patch):
# GNOME Shell extension managers do nothing on Tuna Desktop, so an install
# of one offers Tuna's Extensions app instead and is never carried out.
# Bazaar runs this inside its sandbox once per hook stage
# (gitlab.gnome.org/World/bazaar docs/overview.md, "Hooks") and reads the
# answer from stdout.

case "$BAZAAR_HOOK_STAGE" in
setup)
    # Only installs; updates and removals pass through.
    if [ "$BAZAAR_TS_TYPE" = install ]; then echo ok; else echo pass; fi
    ;;
setup-dialog)
    echo ok
    ;;
teardown-dialog)
    if [ "$BAZAAR_HOOK_DIALOG_RESPONSE_ID" = open-extensions ]; then echo ok; else echo abort; fi
    ;;
catch)
    echo abort
    ;;
action)
    # nohup and the background job keep Bazaar from waiting on the app.
    nohup flatpak-spawn --host /usr/bin/tuna-extensions >/dev/null 2>&1 &
    ;;
teardown)
    echo deny
    ;;
esac
exit 0
