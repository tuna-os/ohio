kind: manual
description: |
  Disable seatd.service by preset so libseat uses systemd-logind.

  freedesktop-sdk.bst:components/libseat.bst (pulled in by
  tuna/tuna-desktop.bst and gaming/gamescope.bst) builds seatd with
  -Dlibseat-logind=systemd and installs seatd.service (ExecStart=seatd -g
  seat, WantedBy=multi-user.target). Because Dakota/Ohio system presets have
  no catch-all disable rule, preset-all enables seatd.service at image build
  without creating a seat group, causing seatd to hit its restart limit on
  every boot.

  Tuna Desktop and gamescope run in systemd-logind sessions, which scope
  DRM/input device access to the active session on the seat. Keeping seatd
  disabled avoids running an unused root daemon and preserves logind session
  scoping.

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-seatd.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-seatd.preset" <<'EOF'
    disable seatd.service
    EOF
