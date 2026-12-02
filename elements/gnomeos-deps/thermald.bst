# gnome-build-meta's gnomeos-deps/thermald.bst at the junction ref, with
# only the source ref changed. Intel renamed thermal_daemon's v2.15.x tags
# to v2.5.x, so the pinned v2.15.10 no longer resolves; v2.5.10 is the same
# commit (88369b42). Remove when the junction moves past gnome-build-meta
# commit 8a89846d (master already pins v2.5.13).
kind: autotools

sources:
- kind: git_repo
  url: github:intel/thermal_daemon.git
  track: "v*"
  ref: v2.5.10-0-g88369b42ec523787081b9bf8811b364e2a3d5f2d

build-depends:
- filename: freedesktop-sdk.bst:components/gcc.bst
  config:
    digest-environment: RECC_REMOTE_PLATFORM_chrootRootDigest
- gnome-build-meta.bst:buildsystems/autotools.bst
- gnome-build-meta.bst:sdk/gtk-doc.bst

depends:
- gnome-build-meta.bst:core-deps/upower.bst
- freedesktop-sdk.bst:components/libevdev.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- gnome-build-meta.bst:sdk/glib.bst

variables:
  conf-local: >-
    --with-systemdsystemunitdir=%{indep-libdir}/systemd/system
