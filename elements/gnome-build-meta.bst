kind: junction

sources:
- kind: git_repo
  url: gnome:gnome-build-meta.git
  track: gnome-51
  ref: 51.2-2-g8e34f984977d9dc8843b407649ea6dcc8b881c3c
- kind: patch_queue
  path: patches/gnome-build-meta

config:
  options:
    arch: '%{arch}'
    x86_64_v3: false
    # Compile inside each element's own sandbox. Compiler-level remote
    # execution makes buildbox-casd start a second sandbox per source file,
    # which limits the whole execution host to about one compile a second.
    # passthrough also keeps build sandboxes from writing compile results into
    # the shared action cache, unlike upload-local-build. See docs/ci.md.
    recc: passthrough
    (?):
    - arch == 'x86_64' and x86_64_v3:
        x86_64_v3: true

  overrides:
    # This along with the patches is required and has to match what gnome-build-meta is using
    freedesktop-sdk.bst: freedesktop-sdk.bst

    # Replace the element so the OCI image doesn't have any apps
    core/meta-gnome-core-apps.bst: core/meta-gnome-core-apps.bst

    # Ohio: GNOME core without GNOME Shell and Mutter; Tuna Desktop replaces them
    core/meta-gnome-core-shell.bst: tuna/meta-gnome-core-shell.bst

    # Ohio: Orca built with its Spiel backend (default stays Speech Dispatcher)
    core/orca.bst: tuna/orca.bst

    # Ohio: GNOME Online Accounts with the Matrix provider and the PKCE fix
    # carried from tuna-os/gnome-online-accounts (see the element)
    core-deps/gnome-online-accounts.bst: tuna/gnome-online-accounts.bst

    # Ohio: evolution-data-server that sets up accounts of GNOME Online
    # Accounts' OAuth mail provider (see the element)
    core-deps/evolution-data-server.bst: tuna/evolution-data-server.bst

    # Ohio: GTK with GdkContentProvider:sensitive, so GTK password managers
    # can keep copies out of clipboard history (see the element)
    sdk/gtk.bst: tuna/gtk.bst

    # Ohio: xdg-desktop-portal with the SaveRestore portal (see the element)
    core-deps/xdg-desktop-portal-base.bst: tuna/xdg-desktop-portal-base.bst

    # Ohio: Settings with Tuna Desktop's colour filter rows on the Seeing
    # page (see the element)
    core/gnome-control-center.bst: tuna/gnome-control-center.bst

    # Ohio: Initial Setup with the AI Assistant page in first-login mode
    # (see the element)
    core/gnome-initial-setup.bst: tuna/gnome-initial-setup.bst

    # Override to track bootc ahead of gnome-build-meta upstream (gnome-50 is at v1.12.1)
    # Remove when gnome-50 ships bootc >= v1.15.1 and files are identical
    gnomeos-deps/bootc.bst: gnomeos-deps/bootc.bst

    # thermal_daemon renamed its v2.15.x tags to v2.5.x; same commit, new tag name
    gnomeos-deps/thermald.bst: gnomeos-deps/thermald.bst

    # Install dnsmasq under %{prefix}; see the element for the exit condition
    freedesktop-sdk-extra.bst:components/dnsmasq.bst: core/dnsmasq.bst

    # Ship the Go distrobox, as Dakota does. Without this override
    # gnome-build-meta still pulls in the shell distrobox, which stages over
    # bluefin/distrobox.bst and gives the stacks above it keys Dakota's cache
    # does not have.
    freedesktop-sdk-extra.bst:components/distrobox.bst: bluefin/distrobox.bst

    gnomeos-deps/plymouth-gnome-theme.bst: bluefin/plymouth-bluefin-theme.bst

    # Replace the element so the OCI image generates Bluefin's os-release file
    oci/integration/os-release.bst: oci/os-release.bst

    # Kernel modules: signed in publish builds, plain everywhere else
    gnomeos/initramfs/signed-modules.bst: bluefin/unsigned-modules.bst
    (?):
    - secure_boot_signing == true:
        gnomeos/initramfs/signed-modules.bst: bluefin/signed-modules.bst
    - aurora == true:
        oci/initramfs/deps.bst: aurora/initramfs-deps.bst

    plugins/buildstream-plugins.bst: plugins/buildstream-plugins.bst
    plugins/buildstream-plugins-community.bst: plugins/buildstream-plugins-community.bst
