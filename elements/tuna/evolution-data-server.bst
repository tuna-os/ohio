# Overrides gnome-build-meta's core-deps/evolution-data-server.bst (see the
# junction in elements/gnome-build-meta.bst): the same 3.62.2 release with
# the patches Ohio carries in patches/evolution-data-server/:
#
# - 0001 maps GNOME Online Accounts' "mail_oauth" provider type, the OAuth
#   sign-in to mail servers (#359), to the webdav collection backend (#365).
#   Without it such an account gets no mail, calendar or contacts here.
#   Carried for as long as that provider is.
# - 0002 adds the SASL mechanism OAUTHBEARER (RFC 7628), which the servers of
#   that provider must offer; 3.62.2 has only XOAUTH2 (#372).
# - 0003 uses it for the mail of "mail_oauth" accounts. Others keep XOAUTH2.
# - 0004 sends the access token of such an account only to the https host and
#   port of its CalDAV and CardDAV addresses, also after a redirect and for
#   URLs found in the discovery (#371). Accounts of other types have no such
#   limit set and work as in the release. `just test-eds-oauth-origins` tests
#   it. Carried for as long as 0001 is.
# - 0005 maps the "icloud" provider type (#396) to the webdav collection
#   backend, as 0001 does for "mail_oauth". Carried for as long as that
#   provider is.
#
# scripts/eds-mail-oauth-test.sh builds the release with the patches and runs
# the tests of 0002 and 0003.
#
# Keep the source, dependencies and options in step with upstream's element;
# when gnome-build-meta moves evolution-data-server to a new release, rebase
# the patches onto it and copy the new release's function into
# scripts/testdata/evolution-data-server/. The build tools are
# freedesktop-sdk's cmake stack in place of GNOME's recc wrapper.
kind: cmake

sources:
- kind: tar
  url: gnome_downloads:evolution-data-server/3.62/evolution-data-server-3.62.2.tar.xz
  ref: 7872fc206b682e8fd8899bb251ad8790704f7b84f3bade48700051333573253d
- kind: patch_queue
  path: patches/evolution-data-server

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- gnome-build-meta.bst:sdk/gobject-introspection.bst
- gnome-build-meta.bst:sdk/vala.bst
- freedesktop-sdk.bst:components/gperf.bst

depends:
- gnome-build-meta.bst:core-deps/gnome-online-accounts.bst
- gnome-build-meta.bst:core-deps/libcanberra.bst
- gnome-build-meta.bst:core-deps/libgweather.bst
- gnome-build-meta.bst:sdk/gcr.bst
- gnome-build-meta.bst:sdk/gtk+-3.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libsecret.bst
- gnome-build-meta.bst:sdk/libsoup.bst
- gnome-build-meta.bst:sdk/webkitgtk-6.0.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/openldap.bst
- freedesktop-sdk.bst:components/libical.bst
- freedesktop-sdk.bst:components/nspr.bst
- freedesktop-sdk.bst:components/nss.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  # gnome-build-meta sets the first three for all of its cmake elements.
  cmake-local: >-
    -DCMAKE_BUILD_TYPE=RelWithDebInfo
    -DCMAKE_C_FLAGS_RELWITHDEBINFO="-DNDEBUG"
    -DCMAKE_CXX_FLAGS_RELWITHDEBINFO="-DNDEBUG"
    -DLIB_INSTALL_DIR=%{libdir}
    -DSYSCONF_INSTALL_DIR=%{sysconfdir}
    -DENABLE_GTK=ON
    -DENABLE_OAUTH2_WEBKITGTK=OFF
    -DENABLE_GTK4=ON
    -DENABLE_INTROSPECTION=ON
    -DENABLE_VALA_BINDINGS=ON
    -DENABLE_UOA=OFF
    -DENABLE_GOOGLE_AUTH=OFF
    -DWITH_GWEATHER4=ON
    -DWITH_LIBDB=OFF
    -DENABLE_GOOGLE=OFF
