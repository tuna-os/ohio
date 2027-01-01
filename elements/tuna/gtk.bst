# Overrides gnome-build-meta's sdk/gtk.bst (see the junction in
# elements/gnome-build-meta.bst): the same GTK 4.24.1 release with the
# patches Ohio carries in patches/gtk/:
#
# - 0001 adds GdkContentProvider:sensitive
#   (gdk_content_provider_set_sensitive/get_sensitive). A sensitive
#   clipboard on Wayland also offers x-kde-passwordManagerHint = "secret",
#   KDE's convention that Klipper honours and KeePassXC sets, so GTK
#   password managers can keep their copies out of clipboard history
#   (Tuna Desktop's, tuna-desktop docs/design/clipboard-history.md, and
#   any other). Owner decision on tuna-os/tuna-desktop#1556. Pending
#   upstream: drop it once GTK ships an equivalent API, and move apps to
#   that.
# - 0002 to 0013 are session save and restore (GtkRestorable, GtkStateNode
#   and GtkApplication saving through them, registered with the
#   SaveRestore portal): Adrian Vovk's unfinished avovk/async-state-saving
#   branch, completed for Tuna Desktop (tuna-desktop
#   docs/design/session-restore.md). Proven there with
#   scripts/tuna-session-restore-full-proof; drop them once GTK ships it.
#   They are copies of tuna-desktop's patches/gtk-session-restore: change
#   them there first (docs/patches.md, scripts/session_patches.py).
#
# Only host GTK apps get these: Flatpak apps use the GNOME runtime's GTK.
#
# Keep the source, dependencies, options and split rules in step with
# upstream's element; when gnome-build-meta moves GTK to a new release,
# rebase the patch onto it. The build tools are freedesktop-sdk's meson
# stack in place of GNOME's recc wrapper.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:gtk/4.24/gtk-4.24.1.tar.xz
  ref: e98abe720e16129c8c0f50761dee0a2e9ae2478055e31018f6cf977fcf6513e9
- kind: patch_queue
  path: patches/gtk

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- gnome-build-meta.bst:sdk/gi-docgen.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst
- gnome-build-meta.bst:sdk/pygobject.bst
- gnome-build-meta.bst:sdk/sysprof-minimal.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/sassc.bst
- freedesktop-sdk.bst:components/python3-docutils.bst
- freedesktop-sdk.bst:components/shaderc.bst
- freedesktop-sdk.bst:components/vulkan-headers.bst

depends:
- gnome-build-meta.bst:sdk/at-spi2-core.bst
- gnome-build-meta.bst:sdk/gdk-pixbuf.bst
- gnome-build-meta.bst:sdk/glib.bst
- gnome-build-meta.bst:sdk/glycin.bst
- gnome-build-meta.bst:sdk/graphene.bst
- gnome-build-meta.bst:sdk/pango.bst
- freedesktop-sdk.bst:components/cups.bst
- freedesktop-sdk.bst:components/gstreamer-plugins-bad.bst
- freedesktop-sdk.bst:components/gstreamer-plugins-base.bst
- freedesktop-sdk.bst:components/gstreamer.bst
- freedesktop-sdk.bst:components/hicolor-icon-theme.bst
- freedesktop-sdk.bst:components/libepoxy.bst
- freedesktop-sdk.bst:components/libxkbcommon.bst
- freedesktop-sdk.bst:components/vulkan-icd-loader.bst
- freedesktop-sdk.bst:components/wayland-protocols.bst
- freedesktop-sdk.bst:components/wayland.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  meson-local: >-
    -Dbroadway-backend=true
    -Ddocumentation=true
    -Dman-pages=true
    -Dsysprof=enabled

public:
  bst:
    split-rules:
      devel:
        (>):
        # development utilities
        - '%{bindir}/gtk-builder-tool'

        # demos
        - '%{bindir}/gtk4-demo-application'
        - '%{bindir}/gtk4-demo'
        - '%{bindir}/gtk4-icon-editor'
        - '%{bindir}/gtk4-node-editor'
        - '%{bindir}/gtk4-print-editor'
        - '%{bindir}/gtk4-widget-factory'

        - '%{datadir}/applications/org.gtk.Demo4.desktop'
        - '%{datadir}/applications/org.gtk.gtk4.NodeEditor.desktop'
        - '%{datadir}/applications/org.gtk.IconBrowser4.desktop'
        - '%{datadir}/applications/org.gtk.PrintEditor4.desktop'
        - '%{datadir}/applications/org.gtk.Shaper.desktop'
        - '%{datadir}/applications/org.gtk.WidgetFactory4.desktop'
        - '%{datadir}/metainfo/org.gtk.Demo4.appdata.xml'
        - '%{datadir}/metainfo/org.gtk.gtk4.NodeEditor.appdata.xml'
        - '%{datadir}/metainfo/org.gtk.IconBrowser4.appdata.xml'
        - '%{datadir}/metainfo/org.gtk.PrintEditor4.appdata.xml'
        - '%{datadir}/metainfo/org.gtk.WidgetFactory4.appdata.xml'

        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.Demo4.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.gtk4.NodeEditor.Devel.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.gtk4.NodeEditor.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.PrintEditor4.Devel.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.PrintEditor4.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.Shaper.Devel.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.Shaper.svg'
        - '%{datadir}/icons/hicolor/scalable/apps/org.gtk.WidgetFactory4.svg'
        - '%{datadir}/icons/hicolor/symbolic/apps/org.gtk.Demo4-symbolic.svg'
        - '%{datadir}/icons/hicolor/symbolic/apps/org.gtk.gtk4.NodeEditor-symbolic.svg'
        - '%{datadir}/icons/hicolor/symbolic/apps/org.gtk.PrintEditor4-symbolic.svg'
        - '%{datadir}/icons/hicolor/symbolic/apps/org.gtk.Shaper-symbolic.svg'
        - '%{datadir}/icons/hicolor/symbolic/apps/org.gtk.WidgetFactory4-symbolic.svg'

        - '%{libdir}/libgtk-4.so'
