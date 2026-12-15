# Boot-time reconciliation of retained /etc/xdg/mimeapps.list stock defaults
# after an in-place bootc switch from Bluefin, Dakota, or an earlier Ohio
# deployment (tuna-os/ohio#187). Unmodified earlier stock files are updated to
# the canonical image copy (/usr/share/ohio/xdg/mimeapps.list, mirrored by
# bluefin/common.bst), while local administrator edits and deletions are
# preserved with a .ohio-new sidecar and conflict diagnostic.
kind: manual

sources:
- kind: local
  path: files/tuna/mimeapps-migrate

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 stock-digests.json "%{install-root}%{datadir}/ohio/mimeapps-stock-digests.json"
  - install -Dm0755 ohio-mimeapps-migrate "%{install-root}%{prefix}/libexec/ohio-mimeapps-migrate"
  - install -Dm0644 ohio-mimeapps-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-mimeapps-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
  - ln -sf ../ohio-mimeapps-migrate.service "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-mimeapps-migrate.service"
  - install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-mimeapps-migrate.preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-mimeapps-migrate.preset" <<'PRESET'
    enable ohio-mimeapps-migrate.service
    PRESET
