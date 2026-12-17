# One-shot cleanup of /etc/systemd/system/*.wants links to units Ohio does not
# ship, inherited from an in-place bootc switch from Bluefin (tuna-os/ohio#262).
# It only removes links; it does not apply presets (tuna-os/ohio#274).
kind: manual

sources:
- kind: local
  path: files/tuna/systemd-links-migrate

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

config:
  install-commands:
  - install -Dm0755 ohio-systemd-links-migrate "%{install-root}%{prefix}/libexec/ohio-systemd-links-migrate"
  - install -Dm0644 ohio-systemd-links-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-systemd-links-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
  - ln -sf ../ohio-systemd-links-migrate.service "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-systemd-links-migrate.service"
