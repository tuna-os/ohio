# Overrides gnome-build-meta's core-deps/xdg-desktop-portal-base.bst (see
# the junction in elements/gnome-build-meta.bst): the same 1.22.1 with the
# patches in patches/xdg-desktop-portal/, which add
# org.freedesktop.portal.SaveRestore (draft flatpak/xdg-desktop-portal#1818
# with fixes). Tuna's compositor is its backend (tuna-session.portal,
# tuna/tuna-desktop.bst). They are copies of tuna-desktop's
# patches/xdg-desktop-portal-save-restore: change them there first
# (docs/patches.md, scripts/session_patches.py).
#
# Keep the sources, dependencies, options and split rules in step with
# upstream's element; when gnome-build-meta moves to a new release, rebase
# the patches onto it.
kind: meson

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/flatpak-minimal.bst
- freedesktop-sdk.bst:components/fontconfig.bst
- freedesktop-sdk.bst:components/fuse3.bst
- freedesktop-sdk.bst:components/geoclue-libs.bst
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/libgudev.bst
- freedesktop-sdk.bst:components/pipewire.bst
- freedesktop-sdk.bst:components/wireplumber.bst
- gnome-build-meta.bst:sdk/libdex.bst

variables:
  # Upstream's element is in the "gnome" project, and core-deps/
  # xdg-desktop-portal.bst allows the overlap only under that licence folder.
  project_licensedir: "%{datadir}/licenses/gnome"
  meson-local: >-
    -Dtests=disabled
    -Ddocumentation=disabled
    -Dman-pages=disabled

public:
  bst:
    split-rules:
      interfaces:
      - "%{datadir}/pkgconfig/*.pc"
      - "%{datadir}/dbus-1/interfaces"
      - "%{datadir}/dbus-1/interfaces/org.freedesktop.portal*"
      xdp-license:
      - "%{project_licensedir}"
      - "%{project_licensedir}/**"
  cpe:
    product: xdg-desktop-portal

sources:
- kind: git_repo
  url: github:flatpak/xdg-desktop-portal.git
  track: 1.[0-8][02468].*
  ref: 1.22.1-0-g1d20fadc304f6601452b5db65ed91197dba77041
- kind: patch_queue
  path: patches/xdg-desktop-portal
- kind: git_repo
  url: gnome:libglnx.git
  directory: subprojects/libglnx
  ref: ff64d52116ae74f0d25e24f089db28921ea171ff
- kind: git_repo
  url: gnome:gvdb.git
  directory: subprojects/gvdb
  ref: c6f2359cc1d00f16e0a0e2527fa0bc1882b8b5ab
