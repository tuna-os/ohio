# Ohio's Bazaar integration on top of projectbluefin/common's
# (bluefin/common.bst installs Bazaar's preinstall, its config, curated page,
# blocklist and hooks under /etc/bazaar, the host-etc override and
# bazaar.service; patches/common/0008 and 0009 adjust two of those files):
#
# - /etc/bazaar/tuna-hooks.sh: the hook that redirects installs of GNOME
#   Shell extension managers to Tuna's Extensions app (0009);
# - /etc/bazaar/tuna-curated.yaml and its banner: a TunaOS banner and a
#   "Tuna Recommends" row on top of Bluefin's curated page (0010);
# - a user preset that enables bazaar.service, so the store stays warm.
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
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0755 tuna-hooks.sh "%{install-root}%{sysconfdir}/bazaar/tuna-hooks.sh"
  - install -Dm0644 tuna-curated.yaml "%{install-root}%{sysconfdir}/bazaar/tuna-curated.yaml"
  - install -Dm0644 albacore.jpg "%{install-root}%{sysconfdir}/bazaar/tuna-banner.jpg"
  - install -Dm0644 10-ohio-bazaar.preset "%{install-root}%{indep-libdir}/systemd/user-preset/10-ohio-bazaar.preset"
