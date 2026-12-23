# gvfs with a read-only Google Drive backend on the Drive v3 REST API and
# libsoup 3 (patches/gvfs/, #339), decided on tuna-os/tuna-desktop#1976.
# libgdata, which gvfs's deprecated `google` option needs, is not built: it
# depends on the end-of-life libsoup 2.
#
# NOT SHIPPED. No image depends on this element, and gnome-build-meta's
# sdk-deps/gvfs.bst is not overridden, so the image's gvfs and its cache keys
# do not change. What a pull request that changes the patch checks:
# validate.yml resolves this element's graph and fetches its sources, which
# applies the patch, and test.yml builds the same release, patch and options
# on Ubuntu and runs the mock-server tests (scripts/gvfs-google-drive-test.sh).
# No CI job builds this element with BuildStream, so a dependency missing
# below shows only in a local `just bst build tuna/gvfs-google-drive.bst`.
#
# To ship it, override gnome-build-meta's sdk-deps/gvfs.bst with this patch
# queue and -Dgoogle_drive=true, and turn on GNOME Online Accounts'
# google_files option in the same change: without the option no account
# publishes a google-drive:// volume.
#
# Only this backend is built: the other backends' libraries would add nothing
# here. Move the release with each junction bump, to the one that
# gnome-build-meta's sdk-deps/gvfs.bst builds, and rebase the patch onto it.
kind: meson

sources:
- kind: tar
  url: gnome_downloads:gvfs/1.62/gvfs-1.62.0.tar.xz
  ref: dd8e6c255fd3bed5eeb190b59027c88b38e63c1be0932ddce9cfeb48f3c43d0f
- kind: patch_queue
  path: patches/gvfs

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst

depends:
- gnome-build-meta.bst:core-deps/gnome-online-accounts.bst
- gnome-build-meta.bst:sdk/glib.bst
- gnome-build-meta.bst:sdk/gsettings-desktop-schemas.bst
- gnome-build-meta.bst:sdk/json-glib.bst
- gnome-build-meta.bst:sdk/libsoup.bst
- freedesktop-sdk.bst:components/dbus.bst
- freedesktop-sdk.bst:components/libxml2.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  # scripts/gvfs-google-drive-test.sh builds with these options too.
  meson-local: >-
    -Dgoogle_drive=true
    -Dadmin=false
    -Dafc=false
    -Dbluray=false
    -Dcdda=false
    -Ddnssd=false
    -Dfuse=false
    -Dgcr=false
    -Dgcrypt=false
    -Dgphoto2=false
    -Dgudev=false
    -Dkeyring=false
    -Dlibusb=false
    -Dlogind=false
    -Dmtp=false
    -Dnfs=false
    -Donedrive=false
    -Dsftp=false
    -Dsmb=false
    -Dsystemduserunitdir=no
    -Dtmpfilesdir=no
    -Dudisks2=false
    -Dwsdd=false
