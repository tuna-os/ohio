# Login-time move of a Homebrew bluefin-cli inherited from Bluefin to
# tuna-os/tap after an in-place bootc switch (tuna-os/ohio#257). Its old tap,
# ublue-os/experimental-tap, dropped the formula, so `brew upgrade` leaves it
# at a release that greets beside uwelcome. A user unit, because Homebrew
# refuses to run as root. Other bluefin-cli installs are left alone.
kind: manual

sources:
- kind: local
  path: files/tuna/bluefin-cli-migrate

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 ohio-bluefin-cli-migrate "%{install-root}%{prefix}/libexec/ohio-bluefin-cli-migrate"
  - install -Dm0644 ohio-bluefin-cli-migrate.service "%{install-root}%{indep-libdir}/systemd/user/ohio-bluefin-cli-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/user/default.target.wants"
  - ln -sf ../ohio-bluefin-cli-migrate.service "%{install-root}%{indep-libdir}/systemd/user/default.target.wants/ohio-bluefin-cli-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/user-preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/user-preset/80-ohio-bluefin-cli-migrate.preset" <<'PRESET'
    enable ohio-bluefin-cli-migrate.service
    PRESET
