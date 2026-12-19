kind: manual
description: |
  Detect carried-over NVIDIA modules-load, modprobe, vendor, and dangling
  systemd unit links after switching from an NVIDIA deployment onto a
  non-NVIDIA Ohio image, and remove only unmodified stock leftovers with
  checksummed backup and rollback. See tuna-os/ohio#155.

sources:
- kind: local
  path: files/tuna/nvidia-migrate

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- tuna/migrate-common.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 ohio-nvidia-migrate "%{install-root}%{prefix}/libexec/ohio-nvidia-migrate"
  - install -Dm0644 ohio-nvidia-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-nvidia-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/sysinit.target.wants"
  - ln -sf ../ohio-nvidia-migrate.service "%{install-root}%{indep-libdir}/systemd/system/sysinit.target.wants/ohio-nvidia-migrate.service"
  - install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-nvidia-migrate.preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-nvidia-migrate.preset" <<'PRESET'
    enable ohio-nvidia-migrate.service
    PRESET
