# Ohio's Bazaar integration on top of projectbluefin/common's
# (bluefin/common.bst installs Bazaar's preinstall, its config, curated page,
# blocklist and hooks under /etc/bazaar, mirrors them under
# /usr/share/ohio/bazaar, and installs the host-etc override and
# bazaar.service; patches/common/0009 and 0010 adjust bazaar.yaml):
#
# - /etc/bazaar/tuna-hooks.sh: the hook that redirects installs of GNOME
#   Shell extension managers to Tuna's Extensions app (0009);
# - /etc/bazaar/tuna-curated.yaml and its banner: a TunaOS banner and a
#   "Tuna Recommends" row on top of Bluefin's curated page (0010);
# - /usr/libexec/ohio-bazaar-migrate + ohio-bazaar-migrate.service: reconciles
#   inherited /etc/bazaar stock files after bootc switch/upgrade while
#   preserving intentional local edits and reporting conflicts;
# - /usr/bin/gnome-software: opens Bazaar where GNOME would open Software;
# - a user preset that enables bazaar.service, so the store stays warm, and a
#   drop-in that skips it in GDM greeter sessions (no display there).
#
# The shell side (App Details and Uninstall… through Bazaar, its search
# provider) is configured in files/dconf/13-tuna-compass and
# 14-tuna-bazaar (tuna/extension-defaults.bst).
kind: manual

sources:
- kind: local
  path: files/tuna/bazaar
# The curated page's banner: TunaOS's albacore wallpaper, the same file
# tuna/branding.bst installs as the desktop background.
- kind: remote
  url: github-raw:tuna-os/tunaOS/cf4605166b0df249ed748cfdf3133d15e4994855/system_files/usr/share/backgrounds/tunaos/albacore.jpg
  ref: 01f96d5dfba7c2570937eadc71de12388ca11ddf927031786fdbfb0d7b48ea2c
  filename: albacore.jpg

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  # "Find More in Software" in GNOME's Open With window runs this.
  - install -Dm0755 gnome-software "%{install-root}%{bindir}/gnome-software"
  - install -Dm0755 tuna-hooks.sh "%{install-root}%{sysconfdir}/bazaar/tuna-hooks.sh"
  - install -Dm0644 tuna-curated.yaml "%{install-root}%{sysconfdir}/bazaar/tuna-curated.yaml"
  - install -Dm0644 albacore.jpg "%{install-root}%{sysconfdir}/bazaar/tuna-banner.jpg"
  - install -Dm0755 tuna-hooks.sh "%{install-root}%{datadir}/ohio/bazaar/tuna-hooks.sh"
  - install -Dm0644 tuna-curated.yaml "%{install-root}%{datadir}/ohio/bazaar/tuna-curated.yaml"
  - install -Dm0644 albacore.jpg "%{install-root}%{datadir}/ohio/bazaar/tuna-banner.jpg"
  - install -Dm0644 stock-digests.json "%{install-root}%{datadir}/ohio/bazaar-stock-digests.json"
  - install -Dm0755 ohio-bazaar-migrate "%{install-root}%{prefix}/libexec/ohio-bazaar-migrate"
  - install -Dm0644 ohio-bazaar-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-bazaar-migrate.service"
  - install -d "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants"
  - ln -sf ../ohio-bazaar-migrate.service "%{install-root}%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-bazaar-migrate.service"
  - install -Dm0644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-bazaar-migrate.preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-bazaar-migrate.preset" <<'PRESET'
    enable ohio-bazaar-migrate.service
    PRESET
  - install -Dm0644 10-ohio-bazaar.preset "%{install-root}%{indep-libdir}/systemd/user-preset/10-ohio-bazaar.preset"
  - install -Dm0644 10-ohio-skip-greeter.conf "%{install-root}%{indep-libdir}/systemd/user/bazaar.service.d/10-ohio-skip-greeter.conf"
  - install -Dm0644 20-ohio-bazaar-daemon.conf "%{install-root}%{indep-libdir}/systemd/user/bazaar.service.d/20-ohio-bazaar-daemon.conf"
