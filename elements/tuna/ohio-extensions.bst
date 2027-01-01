# Ohio's own Tuna extensions (extensions/README.md): what Dakota's GNOME Shell
# extensions do that Tuna Desktop does not build in. Valent, BudsLink, Custom
# Command Menu, Sync Folder, Power Status and Tailscale, each a program of its
# own with a manifest. Which ones run by default is
# files/tuna-extensions/zz3-tuna-extensions.gschema.override.
#
# They link tuna-desktop's extension SDK at the revision extensions/Cargo.toml
# names, not at tuna/tuna-desktop.bst's: the protocol between them only grows.
# The crate list is extensions/Cargo.lock's. `bst source track` writes it again
# after a change there, and scripts/test_ohio_extensions.py fails when the two
# differ.
kind: manual

sources:
- kind: local
  path: extensions
- kind: cargo2
  url: crates:crates
  ref:
  - kind: registry
    name: aes
    version: 0.9.4
    sha: fc0fc36d7440d015b45468ba08a21e80e056ebbd014c611c6298bb7503e04bd1
  - kind: registry
    name: autocfg
    version: 1.5.2
    sha: 107d767ae7f210ff0fc54d5c3a5b82d419af40bac5d038cc0a8a85c1c9720d0c
  - kind: registry
    name: bitflags
    version: 2.13.2
    sha: 3ded4057c258ba199e2d26386d3af3780957ecaee6c4ef4041c6b4b8b97c0b06
  - kind: registry
    name: block-buffer
    version: 0.12.3
    sha: 43e7eabd7bc4da18c621ff9b7b3c6709f373bc4894616cdc37a72d4cf98b5e88
  - kind: registry
    name: block-padding
    version: 0.4.2
    sha: 710f1dd022ef4e93f8a438b4ba958de7f64308434fa6a87104481645cc30068b
  - kind: registry
    name: cbc
    version: 0.2.1
    sha: ce2dc9ee5f88d11e0beb842c88b33c8a5cf0d1329c4b19494af42b07dbfe8896
  - kind: registry
    name: cfg-expr
    version: 0.20.11
    sha: edd44d82755fb9210fb10d9daf8dd7e522da0efe1d5f263cffc5db07725663ff
  - kind: registry
    name: cfg-if
    version: 1.0.5
    sha: 4e7648175b45a9a48536d676f68d918270699102aa8dab5496df06904c914600
  - kind: registry
    name: cipher
    version: 0.5.3
    sha: 45b4c992923b8e9b6bbf40cbc26a6e531c07c128d8baf2ec9ff67fddbfaf88b5
  - kind: registry
    name: cmov
    version: 0.5.4
    sha: 0c9ea0ac24bc397ab3c98583a3c9ba74fa56b09a4449bbe172b9b1ddb016027a
  - kind: registry
    name: const-oid
    version: 0.10.3
    sha: be95d4a884358a21a199689323c29e9256b4a1b315e22f183d155422041d3a9a
  - kind: registry
    name: cpubits
    version: 0.1.1
    sha: 15b85f9c39137c3a891689859392b1bd49812121d0d61c9caf00d46ed5ce06ae
  - kind: registry
    name: cpufeatures
    version: 0.3.2
    sha: 792875f53bfca91efff5671af88fdc4e2522c9f2252002f23045316c3aaaba4f
  - kind: registry
    name: crypto-common
    version: 0.2.2
    sha: ce6e4c961d6cd6c9a86db418387425e8bdeaf05b3c8bc1411e6dca4c252f1453
  - kind: registry
    name: ctutils
    version: 0.4.9
    sha: 46e5308b8efe0682b61acf9a49226e64aadfad52dfe9d6e21566550b0bc3ae13
  - kind: registry
    name: digest
    version: 0.11.3
    sha: f1dd6dbb5841937940781866fa1281a1ff7bd3bf827091440879f9994983d5c2
  - kind: registry
    name: equivalent
    version: 1.0.3
    sha: 00d174d5400e5e8fd687ad1049e2f578285fa914201b1af7e8b112a4546bd826
  - kind: registry
    name: errno
    version: 0.3.15
    sha: e35d6e78f4cebb90e51d543db8fe41528851d6deeef6ef21ebd4bfdc1e784776
  - kind: registry
    name: fastrand
    version: 2.5.0
    sha: da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223
  - kind: registry
    name: futures-channel
    version: 0.3.34
    sha: b1f9e3d69d39e4862ffed03ed071a76f9a13ba1d9109d355b0f0aa6b15e393c4
  - kind: registry
    name: futures-core
    version: 0.3.34
    sha: 92d699e522242e69e3003b94ecc1f960f3a5e015aa7c5d7486e65ad01dd94f5e
  - kind: registry
    name: futures-executor
    version: 0.3.34
    sha: 031b47cf1a3c6cc8bc2fc76cd437f521619387907d469316e7c0bc278f1f5432
  - kind: registry
    name: futures-io
    version: 0.3.34
    sha: 53c0fa8157de1303bfffdaa1cc2a673bfffb60102f76b0ef4441659124373fed
  - kind: registry
    name: futures-macro
    version: 0.3.34
    sha: 9fb9654ba8355388abeb8dcb4fc62f511300867002afc858860463bdd9fe0c44
  - kind: registry
    name: futures-task
    version: 0.3.34
    sha: cd417de3d1d015fc3bfd2b1ea46dfc7bab72ef86f1cc7cc9c78e728b34a6d1fd
  - kind: registry
    name: futures-util
    version: 0.3.34
    sha: 0d50a92467f8ba5dd6e3ee5d4bd04d73ab2e4e1c44474a0674821dfce14b79bc
  - kind: registry
    name: getrandom
    version: 0.4.4
    sha: 5f75376cdd048a779756122d303fbc591883b726d51683b0d6f681990d188f3f
  - kind: registry
    name: gio
    version: 0.22.11
    sha: 536990682bab3b8bf68a78d298ccae69702a114290b096edf2bec6eb2e4013b3
  - kind: registry
    name: gio-sys
    version: 0.22.11
    sha: b9c253490f9a475047f109bf6ccb68c407e9d186b7bfab01849188f4e669e669
  - kind: registry
    name: glib
    version: 0.22.11
    sha: c9c4cbf1972a07741ae5ce9b23a582a90efc69745fc713f8b037b8d962f604da
  - kind: registry
    name: glib-macros
    version: 0.22.11
    sha: d4014e54e2049108c93cf278b64e89f490849402e09b455a25dfa2098cc35093
  - kind: registry
    name: glib-sys
    version: 0.22.11
    sha: 8b01e8b94529c2698b98f765b887f1e001b76195c1e25d1139aa9336019e745d
  - kind: registry
    name: gobject-sys
    version: 0.22.9
    sha: 07595c9ba696bd9819cb6a8df39f08078f3dd679508fe052dd558492c2053834
  - kind: registry
    name: hashbrown
    version: 0.17.2
    sha: 735eaa21a6a5ffb2e84362faaeb90c05ba8e19797ca30428478cb6ea3a4921bc
  - kind: registry
    name: heck
    version: 0.5.0
    sha: 2304e00983f87ffb38b55b444b5e3b60a884b5d30c0fca7d82fe33449bbe55ea
  - kind: registry
    name: hkdf
    version: 0.13.0
    sha: 4aaa26c720c68b866f2c96ef5c1264b3e6f473fe5d4ce61cd44bbe913e553018
  - kind: registry
    name: hmac
    version: 0.13.0
    sha: 6303bc9732ae41b04cb554b844a762b4115a61bfaa81e3e83050991eeb56863f
  - kind: registry
    name: hybrid-array
    version: 0.4.16
    sha: bddab54b28b8a2c2c8b5c976a5a325b3f166910cf5b0f64f0a415e9317072a89
  - kind: registry
    name: indexmap
    version: 2.15.0
    sha: 79f7d9f3c5adb32b20c91a75e49ba642d67cf8a0c3df7432e685f2bfefa14b78
  - kind: registry
    name: inout
    version: 0.2.6
    sha: 3a580c13f0ffc335ef42dd3f6b1a41b726051c5e1656d9a3aa6fddb3c5dfbbf9
  - kind: registry
    name: itoa
    version: 1.0.19
    sha: 3bd1574e617a9a6c1f8f8181bd7e841e1f20e4277607ef28945765188d6284d4
  - kind: registry
    name: libc
    version: 0.2.192
    sha: 8cccbe505377e09edd634cc071be482879f2a2c6e8503a71693da34dba924308
  - kind: registry
    name: linux-raw-sys
    version: 0.12.1
    sha: 32a66949e030da00e8c7d4434b251670a91556f4144941d37452769c25d58a53
  - kind: registry
    name: memchr
    version: 2.8.4
    sha: 4566d79b1fa17cb1520b5ec00f8d8865b2121b8e2e27a6ebbac504f45d86eb36
  - kind: registry
    name: num-bigint
    version: 0.5.1
    sha: 93e7820bc0a80a0238e650327316f929ba18d5be054b647490a3a6a339f3e7c0
  - kind: registry
    name: num-integer
    version: 0.1.47
    sha: 7ce2d95d4b3734dc35aa2f45e1aa22cd416814592a4f9d9205e11affd5b8e10b
  - kind: registry
    name: num-traits
    version: 0.2.19
    sha: 071dfc062690e90b734c0b2273ce72ad0ffa95f0c74596bc250dcfd960262841
  - kind: registry
    name: once_cell
    version: 1.21.4
    sha: 9f7c3e4beb33f85d45ae3e3a1792185706c8e16d043238c593331cc7cd313b50
  - kind: registry
    name: pin-project-lite
    version: 0.2.19
    sha: f120c8d5021b34abd2f2ffd7ee96687cbcd6c54a3e68d86b6169f4a5cd480ffe
  - kind: registry
    name: pkg-config
    version: 0.3.34
    sha: f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548
  - kind: registry
    name: proc-macro2
    version: 1.0.113
    sha: 00f528c9ee4b908f08eb962dc889d0131b4f10de6eecd9e83c18fbaee1bef229
  - kind: registry
    name: quote
    version: 1.0.47
    sha: 1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001
  - kind: registry
    name: r-efi
    version: 7.2.0
    sha: 985ede7b27e96936c369ba18787c9178af0ef38d130792fc88e936242a7071c4
  - kind: registry
    name: rustix
    version: 1.1.7
    sha: 78fc28619c8989d5a51b5e9d2aa50debdfbb0ede0659b117f31a1bf800072f51
  - kind: registry
    name: serde
    version: 1.0.230
    sha: 8437a8b4601ee770ce0c773480d21c760ee62f8fd64acfa662c4ab70a984f7a9
  - kind: registry
    name: serde_core
    version: 1.0.230
    sha: 10d1b8f4d9b0d838d1d99669695e4f1624eee663c864b8082bf19e9ee97d9d28
  - kind: registry
    name: serde_derive
    version: 1.0.230
    sha: b0ae7ca74a3d1f19b1f0505dd53c9be96d8f4b54175516764124da7422cfb85e
  - kind: registry
    name: serde_json
    version: 1.0.157
    sha: debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc
  - kind: registry
    name: serde_spanned
    version: 1.1.3
    sha: 9c187e0a369471c550af028cba56d4f4fa2a489ad28151ae95a4d340a2a8b782
  - kind: registry
    name: sha2
    version: 0.11.3
    sha: 820083d430c52864bf834423fc988cbcf61685d6f9d22a765a64e3f6cfe3521c
  - kind: registry
    name: slab
    version: 0.4.12
    sha: 0c790de23124f9ab44544d7ac05d60440adc586479ce501c1d6d7da3cd8c9cf5
  - kind: registry
    name: smallvec
    version: 1.16.7
    sha: a45c9b37f353e2af7d6d19bee9af91fb0c46dec0cdf92fa014e882ee916cb56b
  - kind: registry
    name: syn
    version: 3.0.11
    sha: 5a94fe7f87ab77057b1672484e386eb8645b0b9b59db4ee8caca9ee41997aef2
  - kind: registry
    name: system-deps
    version: 9.0.1
    sha: db551ad38aac61d5e0343e0eeeb0163be3115c4e23b6a025959570ee0c03c67d
  - kind: registry
    name: target-lexicon
    version: 0.13.5
    sha: adb6935a6f5c20170eeceb1a3835a49e12e19d792f6dd344ccc76a985ca5a6ca
  - kind: registry
    name: tempfile
    version: 3.27.0
    sha: 32497e9a4c7b38532efcdebeef879707aa9f794296a4f0244f6f69e9bc8574bd
  - kind: registry
    name: toml
    version: 1.2.3+spec-1.1.0
    sha: 26b1f26e9485c1fa43ee89fe76e9f3fb9e2e52bb227f8594b4d687496b83d073
  - kind: registry
    name: toml_datetime
    version: 1.1.3+spec-1.1.0
    sha: 173f25c883cd2176a2d8212155638c0a60d484a9d84546d270866f40f56b6e49
  - kind: registry
    name: toml_parser
    version: 1.1.7+spec-1.1.0
    sha: 0bb28d6e049a9766c3bd91a8326e6179f5b132dec87906bb97018ef7a2f3431a
  - kind: registry
    name: toml_writer
    version: 1.2.0+spec-1.1.0
    sha: 009dbb7700f11c55ef83aebbe4c0e9cf1f1ac0844bd8d6f00dc38f302026e13a
  - kind: git
    commit: 5b1779a0e352e411c30c1c8d3f28a1fffacc5299
    repo: https://github.com/tuna-os/tuna-desktop
    query:
      rev: 5b1779a0e352e411c30c1c8d3f28a1fffacc5299
    name: tuna-extension
    version: 0.1.0
  - kind: git
    commit: 5b1779a0e352e411c30c1c8d3f28a1fffacc5299
    repo: https://github.com/tuna-os/tuna-desktop
    query:
      rev: 5b1779a0e352e411c30c1c8d3f28a1fffacc5299
    name: tuna-shell-agents
    version: 0.1.0
  - kind: registry
    name: typenum
    version: 1.20.1
    sha: b6f5e870be6c3b371b77fe0ee0bafb859fa4964b4404c27de1d380043c4dda20
  - kind: registry
    name: unicode-ident
    version: 1.0.27
    sha: a2c754d6c33795a1c324727428e5a7dedb5b06195f9890bdbcba760d3e246563
  - kind: registry
    name: version-compare
    version: 0.2.2
    sha: 0d4a1f349e2ec5ca1ec3dcaa1baae4dac542a45b9d7ea1778f88ab1ed96e48c9
  - kind: registry
    name: windows-link
    version: 0.2.1
    sha: f0805222e57f7521d6a62e36fa9163bc891acd422f971defe97d64e70d0a4fe5
  - kind: registry
    name: windows-link
    version: 0.101.0
    sha: f4e57b2aae53a240c62b65069a63eaf8d5fa747f5d0d8e670c5210a98847bce4
  - kind: registry
    name: windows-sys
    version: 0.61.2
    sha: ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc
  - kind: registry
    name: windows-sys
    version: 0.101.0
    sha: eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c
  - kind: registry
    name: winnow
    version: 1.0.5
    sha: 8c3b93199df0ab874cdf0c6a94f0a0dc3423fe41f1cafb62b8bd7b1deb277aef
  - kind: registry
    name: zeroize
    version: 1.9.2
    sha: 85ccff8a4805aba1eaa4cd4afcd49f7557dd2cf5fd79ffc37f8959466effc5aa
  - kind: registry
    name: zmij
    version: 1.0.23
    sha: 29666d0abbfad1e3dc4dcf6144730dd3a3ab225bbbdac83319345b1b44ccfc1b

build-depends:
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/pkg-config.bst

depends:
- tuna/tuna-desktop.bst
- gnome-build-meta.bst:sdk/glib.bst
# Extensions that declare dbus-talk (Valent, BudsLink) do not start without it.
- freedesktop-sdk.bst:components/xdg-dbus-proxy.bst
# Runs the Files menus of the Tailscale extension.
- bluefin/nautilus-python.bst

config:
  build-commands:
  - cargo build --offline --frozen --release --bins

  install-commands:
  - |
    for port in target/release/tuna-ext-*; do
      [ -x "$port" ] && [ -f "$port" ] || continue
      install -Dm0755 "$port" "%{install-root}%{prefix}/libexec/tuna-extensions/$(basename "$port")"
    done
    for file in share/tuna/extensions/*.toml share/tuna/extensions/schemas/*.gschema.xml; do
      install -Dm0644 "$file" "%{install-root}%{datadir}/${file#share/}"
    done
  # Icons the shell searches after the user's theme, and the listing pictures
  # the manifests name.
  - install -d "%{install-root}%{datadir}/tuna/extensions/icons"
  - cp -a share/tuna/extensions/icons/hicolor "%{install-root}%{datadir}/tuna/extensions/icons/"
  - cp -a share/tuna/extensions/screenshots "%{install-root}%{datadir}/tuna/extensions/screenshots"
  # Files: Send to Tailscale Device and Share on Tailnet.
  - install -Dm0644 share/nautilus-python/extensions/tuna-tailscale.py "%{install-root}%{datadir}/nautilus-python/extensions/tuna-tailscale.py"
  - install -Dm0644 LICENSE "%{install-root}%{datadir}/licenses/ohio-extensions/LICENSE"

public:
  bst:
    integration-commands:
    # The extensions' private schema directory, tuna/tuna-desktop.bst's own
    # extensions included.
    - glib-compile-schemas --strict %{datadir}/tuna/extensions/schemas
