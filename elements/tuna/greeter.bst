# Ohio's login screen integration and the boot-time reconciliation of a
# retained /etc/gdm/custom.conf.
#
# The login screen is Tuna Desktop's greeter on GDM's daemon in place of GNOME
# Shell (tuna-desktop docs/greeter.md, "Integration point").  The package
# installs the gnome-login drop-in inactive; Ohio enables it by placing it in
# /etc, where it replaces GDM's drop-in of the same name.  Tuna is GDM's
# FallbackSession, and the GNOME Shell sessions that gnome-session installs
# are removed: Ohio ships no gnome-shell.  GNOME Initial Setup's session gets
# the same replacement.
#
# Tuna is also GDM's built-in FallbackSession default (gdm.schemas rewrite in
# the integration commands, tuna-os/ohio#249), so a custom.conf without a
# FallbackSession key, or no custom.conf, already selects Tuna.  That cannot
# help a retained custom.conf that explicitly names a removed session such as
# "gnome": GDM then falls through to gdm/greeter's gnome-greeter and starts the
# greeter in the user's session (tuna-os/ohio#170).
# ohio-gdm-custom-migrate.service runs before GDM and repairs only that
# explicitly stale value.  The upstream greeter session guard is the second
# line of defence.
kind: manual

variables:
  strip-binaries: ""

sources:
- kind: local
  path: files/tuna/custom.conf
- kind: local
  path: files/tuna/gdm-custom-migrate

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- tuna/tuna-desktop.bst
- gnome-build-meta.bst:core/gdm.bst
- freedesktop-sdk.bst:components/python3.bst

config:
  install-commands:
  - install -Dm0644 custom.conf "%{install-root}%{sysconfdir}/gdm/custom.conf"
  - install -Dm0755 ohio-gdm-custom-migrate "%{install-root}%{prefix}/libexec/ohio-gdm-custom-migrate"
  - install -Dm0644 ohio-gdm-custom-migrate.service "%{install-root}%{indep-libdir}/systemd/system/ohio-gdm-custom-migrate.service"
  # Enabled through the preset only, not a wants symlink.
  - install -d "%{install-root}%{indep-libdir}/systemd/system-preset"
  - |
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-ohio-gdm-custom-migrate.preset" <<'PRESET'
    enable ohio-gdm-custom-migrate.service
    PRESET

public:
  bst:
    integration-commands:
    - install -Dm0644 %{datadir}/tuna-desktop/greeter/gnome-login.session.conf %{sysconfdir}/systemd/user/gnome-session@gnome-login.target.d/gnome-login.session.conf
    - rm -fv %{datadir}/wayland-sessions/gnome*.desktop %{datadir}/xsessions/gnome*.desktop
    # GDM dropped its gdm-pin service in 41.3 ("Drop vestigial gdm-pin
    # service"), but gnome-build-meta still installs its 2019 PAM file, which
    # loads pam_pin.so that nothing ships. Removed here, not by a patch to
    # core/gdm.bst, so GDM keeps Dakota's cache key.
    - rm -fv %{sysconfdir}/pam.d/gdm-pin
    # Tuna is GDM's built-in FallbackSession too, not only custom.conf's:
    # an admin's or a test harness's own /etc/gdm/custom.conf (automatic
    # login, say) drops our [daemon] FallbackSession=tuna, and GDM then
    # falls back to "gnome" (removed above) and next to the first session
    # by name, gdm/greeter's gnome-greeter, which starts the greeter in the
    # user's session (tuna-os/ohio#170, tuna-desktop#1842).
    - |
      schemas=%{datadir}/gdm/gdm.schemas
      sed -i '\#<key>daemon/FallbackSession</key>#,\#</schema>#s#<default>gnome</default>#<default>tuna</default>#' "$schemas"
      sed -n '\#<key>daemon/FallbackSession</key>#,\#</schema>#p' "$schemas" | grep -q '<default>tuna</default>' || {
        echo "ERROR: GDM's daemon/FallbackSession default in $schemas changed upstream; re-fit Tuna as the fallback" >&2
        exit 1
      }
    # GNOME Initial Setup without GNOME Shell (tuna-desktop #1430/#1431):
    # once Tuna Desktop ships the drop-in, it replaces gnome-initial-setup's
    # own, so a fresh install can create its first account.
    - |
      if [ -f %{datadir}/tuna-desktop/initial-setup/gnome-initial-setup.conf ]; then
        install -Dm0644 %{datadir}/tuna-desktop/initial-setup/gnome-initial-setup.conf \
          %{sysconfdir}/systemd/user/gnome-session@gnome-initial-setup.target.d/gnome-initial-setup.conf
      fi
