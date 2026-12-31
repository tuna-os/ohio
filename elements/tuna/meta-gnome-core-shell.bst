# Overrides gnome-build-meta's core/meta-gnome-core-shell.bst (see the
# junction in elements/gnome-build-meta.bst): GNOME core without GNOME Shell
# and Mutter, which Tuna Desktop replaces. GDM, gnome-session and the
# settings daemon stay: the login screen runs as GDM's gnome-login session
# (tuna/greeter.bst). Keep in step with upstream's list at each junction bump.
# No sushi: Dakota's gnome-build-meta patch 0006 removes it, so Dakota's cache
# has no papers or sushi for this graph and Ohio built both (about 10 min of
# core per junction bump, run 48148720021).
# No gnome-tour: it teaches GNOME Shell's gestures, and Tuna Desktop has its
# own tour.
kind: stack
depends:
- gnome-build-meta.bst:core/gdm.bst
- gnome-build-meta.bst:core/gnome-backgrounds.bst
- gnome-build-meta.bst:core/gnome-bluetooth.bst
- gnome-build-meta.bst:core/gnome-color-manager.bst
- gnome-build-meta.bst:core/gnome-control-center.bst
- gnome-build-meta.bst:core/gnome-desktop.bst
- gnome-build-meta.bst:core/gnome-initial-setup.bst
- gnome-build-meta.bst:core/gnome-menus.bst
- gnome-build-meta.bst:core/gnome-remote-desktop.bst
- gnome-build-meta.bst:core/gnome-session.bst
- gnome-build-meta.bst:core/gnome-settings-daemon.bst
- gnome-build-meta.bst:core/gnome-user-docs.bst
- gnome-build-meta.bst:core/gnome-user-share.bst
- gnome-build-meta.bst:core/gvfs-daemon.bst
# Orca with its Spiel backend; also the junction's override of core/orca.bst.
- tuna/orca.bst
- gnome-build-meta.bst:core/rygel.bst
- gnome-build-meta.bst:core/tecla.bst
- gnome-build-meta.bst:sdk/adwaita-icon-theme.bst
- gnome-build-meta.bst:sdk/glib-networking.bst
- gnome-build-meta.bst:sdk/gsettings-desktop-schemas.bst
