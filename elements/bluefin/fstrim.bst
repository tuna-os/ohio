kind: manual
description: |
  util-linux's weekly TRIM: fstrim.service, fstrim.timer and a preset that
  enables the timer, for the filesystems btrfs discard=async does not cover
  (ext4 /boot, the ESP).

  Workaround: freedesktop-sdk builds util-linux with -Dsystemd=disabled, so
  its meson.build skips both units although the image has /usr/bin/fstrim:
  https://gitlab.com/freedesktop-sdk/freedesktop-sdk/-/blob/freedesktop-sdk-26.08.6/elements/components/_private/util-linux-base.bst
  files/fstrim holds util-linux v2.42.4's sys-utils/fstrim.service.in and
  fstrim.timer, unchanged. Remove this element and files/fstrim once the
  freedesktop-sdk junction installs fstrim.timer; keep the preset if nothing
  else enables the timer.

sources:
- kind: local
  path: files/fstrim

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/sed.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -d "%{install-root}%{indep-libdir}/systemd/system"
    sed 's|@sbindir@|/usr/bin|' fstrim.service.in \
      > "%{install-root}%{indep-libdir}/systemd/system/fstrim.service"
    chmod 644 "%{install-root}%{indep-libdir}/systemd/system/fstrim.service"
  - |
    install -Dm644 fstrim.timer "%{install-root}%{indep-libdir}/systemd/system/fstrim.timer"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-fstrim.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-fstrim.preset" <<'EOF'
    enable fstrim.timer
    EOF
