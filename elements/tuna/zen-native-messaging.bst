# Lets add-ons in Flatpak Zen reach their programs on the host: credentialsd's
# (tuna/credentialsd.bst), KeePassXC's and the like. common does the same for
# Firefox, see bluefin/common.bst. Zen itself is not preinstalled.
#
# Zen's Flatpak has neither the permission nor the preference. Drop the
# override once app.zen_browser.zen has --talk-name for the proxy, and the
# rest once Firefox turns the preference on by default.
kind: manual

sources:
- kind: local
  path: files/tuna/zen

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""
  zen: app.zen_browser.zen

config:
  install-commands:
  - install -Dm0644 99-ohio.js "%{install-root}%{datadir}/tuna/zen-systemconfig/defaults/pref/99-ohio.js"
  - install -Dm0644 flatpak-override "%{install-root}%{datadir}/factory/var/lib/flatpak/overrides/%{zen}"
  - |
    install -d "%{install-root}%{indep-libdir}/tmpfiles.d"
    # The extension Zen mounts at /app/etc/zen, always the booted image's.
    printf '%s\n' \
      'L+ /var/lib/flatpak/extension/%{zen}.systemconfig/%{arch}/stable - - - - %{datadir}/tuna/zen-systemconfig' \
      'L /var/lib/flatpak/overrides/%{zen} - - - - %{datadir}/factory/var/lib/flatpak/overrides/%{zen}' \
      > "%{install-root}%{indep-libdir}/tmpfiles.d/zen-flatpak.conf"
