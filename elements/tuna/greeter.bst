# Ohio's login screen: Tuna Desktop's greeter on GDM's daemon in place of
# GNOME Shell (tuna-desktop docs/greeter.md, "Integration point"). The
# package installs the gnome-login drop-in inactive; Ohio enables it by
# placing it in /etc, where it replaces GDM's drop-in of the same name.
# Tuna is GDM's FallbackSession, and the GNOME Shell sessions that
# gnome-session installs are removed: Ohio ships no gnome-shell. GNOME
# Initial Setup's session gets the same replacement.
kind: manual

variables:
  strip-binaries: ""

sources:
- kind: local
  path: files/tuna/custom.conf

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- tuna/tuna-desktop.bst
- gnome-build-meta.bst:core/gdm.bst

config:
  install-commands:
  - install -Dm0644 custom.conf "%{install-root}%{sysconfdir}/gdm/custom.conf"

public:
  bst:
    integration-commands:
    - install -Dm0644 %{datadir}/tuna-desktop/greeter/gnome-login.session.conf %{sysconfdir}/systemd/user/gnome-session@gnome-login.target.d/gnome-login.session.conf
    - rm -fv %{datadir}/wayland-sessions/gnome*.desktop %{datadir}/xsessions/gnome*.desktop
    # GNOME Initial Setup without GNOME Shell (tuna-desktop #1430/#1431):
    # once Tuna Desktop ships the drop-in, it replaces gnome-initial-setup's
    # own, so a fresh install can create its first account.
    - |
      if [ -f %{datadir}/tuna-desktop/initial-setup/gnome-initial-setup.conf ]; then
        install -Dm0644 %{datadir}/tuna-desktop/initial-setup/gnome-initial-setup.conf \
          %{sysconfdir}/systemd/user/gnome-session@gnome-initial-setup.target.d/gnome-initial-setup.conf
      fi
