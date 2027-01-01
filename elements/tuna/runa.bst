# Runa Tuna (tuna-desktop's runa/): Tuna Desktop with its shell and settings
# drawn by Rune instead of GTK. Its session file is the default one, "Tuna
# Desktop" (wayland-sessions/tuna.desktop, so accounts and GDM's
# FallbackSession that name `tuna` land on Runa), and it brings Tuna Settings.
# Compositor, session and services are tuna/tuna-desktop.bst's. It is the only
# shell: the image ships no GTK shell, so a machine where Runa cannot draw has
# no Tuna session to fall back to (`bootc rollback` returns to the last image).
#
# Moved only by tracking tuna/tuna-desktop.bst (scripts/update_sources.py): the
# shell has to speak the protocol of that element's compositor, so the
# tuna-desktop ref is its commit, Rune and rune-adwaita are what that commit's
# runa/Cargo.toml names, and the crate list comes from runa/Cargo.lock.
# scripts/test_runa_pin.py fails when the commits differ.
#
# Drop the element when tuna/tuna-desktop.bst can build Runa.

kind: manual

sources:
- kind: git_repo
  url: github:tuna-os/tuna-desktop.git
  ref: 27c6b1b18cdbeee28afc87228098d27e73397c92
- kind: git_repo
  url: github:hanthor/rune-adwaita.git
  directory: runa-sources/rune-adwaita
  ref: 308be3e0bc82110244c4af3a7b456b5d7bafe9d8
- kind: git_repo
  url: github:anomalyco/rune.git
  directory: runa-sources/rune
  ref: fe9b5cfd5409a32d66958d3ecad4645197ae2c75
- kind: cargo2
  url: crates:crates
  directory: runa
  ref:
  - kind: registry
    name: adler2
    version: 2.0.1
    sha: 320119579fcad9c21884f5c4861d16174d0e06250625266f50fe6898340abefa
  - kind: registry
    name: aes
    version: 0.9.4
    sha: fc0fc36d7440d015b45468ba08a21e80e056ebbd014c611c6298bb7503e04bd1
  - kind: registry
    name: aho-corasick
    version: 1.1.5
    sha: c982642fa9e8606056828ee9a8505737230110bb1099153c79efe865c59d12ba
  - kind: registry
    name: alloc-no-stdlib
    version: 2.0.4
    sha: cc7bb162ec39d46ab1ca8c77bf72e890535becd1751bb45f64c597edb4c8c6b3
  - kind: registry
    name: alloc-stdlib
    version: 0.2.4
    sha: 0e76a019e91224d279006ff972f1e984179a6e9feb050adba6ce8274aef23195
  - kind: registry
    name: annotate-snippets
    version: 0.11.5
    sha: 710e8eae58854cdc1790fcb56cca04d712a17be849eeb81da2a724bf4bae2bc4
  - kind: registry
    name: anstyle
    version: 1.0.15
    sha: 6c7a9e344b352bef7873e51ff425c2f90d5aa2a252db2b84289c93ff30beb3d7
  - kind: registry
    name: arrayref
    version: 0.3.9
    sha: 76a2e8124351fda1ef8aaaa3bbd7ebbcb486bbcd4225aca0aa0d84bb2db8fecb
  - kind: registry
    name: arrayvec
    version: 0.7.9
    sha: 47a64a0fd06e123e9e3cf3ad01432af17dcab8185e8023edcf184fe696f9675d
  - kind: registry
    name: async-channel
    version: 2.5.0
    sha: 924ed96dd52d1b75e9c1a3e6275715fd320f5f9439fb5a4a11fa51f4221158d2
  - kind: registry
    name: async-io
    version: 2.7.0
    sha: a2e652d45e3db18e801f4895dee115f87caeffee0b3b991606756c2c8a950087
  - kind: registry
    name: async-trait
    version: 0.1.92
    sha: 82f6aeea286b8eb4dd3431a1be1b59d290ace00f5bfd8e2a159bc2a05e2c1667
  - kind: registry
    name: atomic-polyfill
    version: 1.0.3
    sha: 8cf2bce30dfe09ef0bfaef228b9d414faaf7e563035494d7fe092dba54b300f4
  - kind: registry
    name: autocfg
    version: 1.5.2
    sha: 107d767ae7f210ff0fc54d5c3a5b82d419af40bac5d038cc0a8a85c1c9720d0c
  - kind: registry
    name: base64ct
    version: 1.8.3
    sha: 2af50177e190e07a26ab74f8b1efbfe2ef87da2116221318cb1c2e82baf7de06
  - kind: registry
    name: bindgen
    version: 0.72.1
    sha: 993776b509cfb49c750f11b8f07a46fa23e0a1386ffc01fb1e7d343efc387895
  - kind: registry
    name: bitflags
    version: 2.13.2
    sha: 3ded4057c258ba199e2d26386d3af3780957ecaee6c4ef4041c6b4b8b97c0b06
  - kind: registry
    name: block
    version: 0.1.6
    sha: 0d8c1fef690941d3e7788d328517591fecc684c084084702d6ff1641e993699a
  - kind: registry
    name: block-buffer
    version: 0.10.4
    sha: 3078c7629b62d3f0439517fa394996acacc5cbc91c5a20d8c658e77abd503a71
  - kind: registry
    name: block-buffer
    version: 0.12.1
    sha: d2f6c7dbe95a6ed67ad9f18e57daf93a2f034c524b99fd2b76d18fdfeb6660aa
  - kind: registry
    name: block-padding
    version: 0.4.2
    sha: 710f1dd022ef4e93f8a438b4ba958de7f64308434fa6a87104481645cc30068b
  - kind: registry
    name: brotli-decompressor
    version: 5.0.3
    sha: 3a32acac15fe1967bc3986b2a6347dffc965602354ea6f450ad07e8bfd253583
  - kind: registry
    name: bstr
    version: 1.14.0
    sha: a680398c10c7bc0488067c4612226ea905a85f607134b69f3068d505d58c4214
  - kind: registry
    name: bumpalo
    version: 3.20.4
    sha: 87a0cf66fd1eb2fb7b822cb78370d82303750809bc6ba855f3f58e517d3238db
  - kind: registry
    name: bytemuck
    version: 1.25.2
    sha: 95832e849adfb21180ccb6826a99da14e5d266ae5c2e668e1602cf234f153797
  - kind: registry
    name: byteorder
    version: 1.5.1
    sha: 34fb07aac3b9f547c7af8dc897dfe73c10847b6c71130c364bdd7891d979c816
  - kind: registry
    name: byteorder-lite
    version: 0.1.0
    sha: 8f1fe948ff07f4bd06c30984e69f5b4899c516a3ef74f34df92a2df2ab535495
  - kind: registry
    name: bytes
    version: 1.12.2
    sha: 776dfebd015e2d8732c684a2c71003674ccb49457b539b9e82151ba38e96dd7c
  - kind: registry
    name: cbc
    version: 0.2.1
    sha: ce2dc9ee5f88d11e0beb842c88b33c8a5cf0d1329c4b19494af42b07dbfe8896
  - kind: registry
    name: cc
    version: 1.15.0
    sha: 6bcc41d6ea6a5a81790848dd0b869637a838ca83a3947105d9d9e415cb25f915
  - kind: registry
    name: cexpr
    version: 0.6.0
    sha: 6fac387a98bb7c37292057cffc56d62ecb629900026402633ae9160df93a8766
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
    version: 0.5.2
    sha: e8cf2a2c93cd704877c0858356ed03480ff301ee950b43f1cbe4573b088bfa6c
  - kind: registry
    name: clang-sys
    version: 1.9.1
    sha: 157a8ba7b480713b56f4c09fd13fc3e0a22a5dfab8097ba61cbc5feef950788a
  - kind: registry
    name: cmov
    version: 0.5.4
    sha: 0c9ea0ac24bc397ab3c98583a3c9ba74fa56b09a4449bbe172b9b1ddb016027a
  - kind: registry
    name: cobs
    version: 0.3.0
    sha: 0fa961b519f0b462e3a3b4a34b64d119eeaca1d59af726fe450bbba07a9fc0a1
  - kind: registry
    name: color_quant
    version: 1.1.0
    sha: 3d7b894f5411737b7867f4827955924d7c254fc9f4d91a6aad6b097804b1018b
  - kind: registry
    name: concurrent-queue
    version: 2.5.0
    sha: 4ca0197aee26d1ae37445ee532fefce43251d24cc7c166799f4d46817f1d3973
  - kind: registry
    name: const-oid
    version: 0.10.2
    sha: a6ef517f0926dd24a1582492c791b6a4818a4d94e789a334894aa15b0d12f55c
  - kind: registry
    name: cookie-factory
    version: 0.3.3
    sha: 9885fa71e26b8ab7855e2ec7cae6e9b380edff76cd052e07c683a0319d51b3a2
  - kind: registry
    name: cpubits
    version: 0.1.1
    sha: 15b85f9c39137c3a891689859392b1bd49812121d0d61c9caf00d46ed5ce06ae
  - kind: registry
    name: cpufeatures
    version: 0.2.17
    sha: 59ed5838eebb26a2bb2e58f6d5b5316989ae9d08bab10e0e6d103e656d1b0280
  - kind: registry
    name: cpufeatures
    version: 0.3.1
    sha: 5ca28b0ae3115b884660db4118d803791fd6756b6e88f39c0f3f7859060d7566
  - kind: registry
    name: crc32fast
    version: 1.5.6
    sha: fd9ae8fcb3ea71b0b26338b4ffb13006bb175de8fd07921089a906ce7e5e6945
  - kind: registry
    name: critical-section
    version: 1.2.0
    sha: 790eea4361631c5e7d22598ecd5723ff611904e3344ce8720784c93e3d83d40b
  - kind: registry
    name: crossbeam-utils
    version: 0.8.23
    sha: a31eee39dddec8330830986fcd7625edb5a24ec90ea038215273bbc3adb08ac6
  - kind: registry
    name: crypto-common
    version: 0.1.7
    sha: 78c8292055d1c1df0cce5d180393dc8cce0abec0a7102adb6c7b1eef6016d60a
  - kind: registry
    name: crypto-common
    version: 0.2.2
    sha: ce6e4c961d6cd6c9a86db418387425e8bdeaf05b3c8bc1411e6dca4c252f1453
  - kind: registry
    name: ctutils
    version: 0.4.9
    sha: 46e5308b8efe0682b61acf9a49226e64aadfad52dfe9d6e21566550b0bc3ae13
  - kind: registry
    name: data-url
    version: 0.3.2
    sha: be1e0bca6c3637f992fc1cc7cbc52a78c1ef6db076dbf1059c4323d6a2048376
  - kind: registry
    name: digest
    version: 0.10.7
    sha: 9ed9a281f7bc9b7576e61468ba615a66a5c8cfdff42420a70aa82701a3b1e292
  - kind: registry
    name: digest
    version: 0.11.3
    sha: f1dd6dbb5841937940781866fa1281a1ff7bd3bf827091440879f9994983d5c2
  - kind: registry
    name: displaydoc
    version: 0.2.7
    sha: c6232dd377dcc64799954cbd3a9bb882e9cdc1308ccd87b1c098f1fb2eaf82a8
  - kind: registry
    name: downcast-rs
    version: 1.2.1
    sha: 75b325c5dbd37f80359721ad39aca5a29fb04c89279657cffdda8736d0c0b9d2
  - kind: registry
    name: either
    version: 1.19.0
    sha: 0e9c71c2167ca323c882b99918929403426e2373ea17242ff5653e0d5e1058be
  - kind: registry
    name: endi
    version: 1.1.1
    sha: 66b7e2430c6dff6a955451e2cfc438f09cea1965a9d6f87f7e3b90decc014099
  - kind: registry
    name: equivalent
    version: 1.0.3
    sha: 00d174d5400e5e8fd687ad1049e2f578285fa914201b1af7e8b112a4546bd826
  - kind: registry
    name: errno
    version: 0.3.15
    sha: e35d6e78f4cebb90e51d543db8fe41528851d6deeef6ef21ebd4bfdc1e784776
  - kind: registry
    name: euclid
    version: 0.22.14
    sha: f1a05365e3b1c6d1650318537c7460c6923f1abdd272ad6842baa2b509957a06
  - kind: registry
    name: event-listener
    version: 5.4.2
    sha: 5a23add41df1562121a9393cb065eab5146a1242410f23a644851e90cfd669d2
  - kind: registry
    name: event-listener-strategy
    version: 0.5.4
    sha: 8be9f3dfaaffdae2972880079a491a1a8bb7cbed0b8dd7a347f668b4150a3b93
  - kind: registry
    name: fastrand
    version: 2.5.0
    sha: da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223
  - kind: registry
    name: fdeflate
    version: 0.3.7
    sha: 1e6853b52649d4ac5c0bd02320cddc5ba956bdb407c4b75a2c6b75bf51500f8c
  - kind: registry
    name: fearless_simd
    version: 1.4.0
    sha: f01f72121f35ff82c86494a151be666e9f76c6614e4b30a98db901247630d908
  - kind: registry
    name: filtra
    version: 0.1.1
    sha: f4fe2f96c3e8a70b25d12e19aee14e2680d8a8655e568debdc42803873014adc
  - kind: registry
    name: filtra_core
    version: 0.1.1
    sha: 4d882e6081d3977a22432dd752f4b031e0ec36b0dc7b038dd245b48c79b59a85
  - kind: registry
    name: filtra_kernels
    version: 0.1.1
    sha: db6d702fd6fdb7ee6853aa518ede0e9eeb872f3ae0808e461d9f9c0ab2b851dc
  - kind: registry
    name: filtra_types
    version: 0.1.1
    sha: 41f1c187a92e1ee39a2e70ca7c569d53302c13ed721cce8deefe834595263d9f
  - kind: registry
    name: find-msvc-tools
    version: 0.1.18
    sha: 4bdf85a5bc8b49a7a104626cda0d7687a65acf630529b5486b88f92a0d1160c1
  - kind: registry
    name: flate2
    version: 1.1.11
    sha: 626d4928326b646e70f65ed36fc7cf9f206bdb68a0019ee7c6b4709da4e084c4
  - kind: registry
    name: float-cmp
    version: 0.9.0
    sha: 98de4bbd547a563b716d8dfa9aad1cb19bfab00f4fa09a6a4ed21dbcf44ce9c4
  - kind: registry
    name: form_urlencoded
    version: 1.2.3
    sha: afa489199eaffb1211795df1c6236ce1ad0d41a6fa45250add73e3b02420f06e
  - kind: registry
    name: freedesktop-desktop-entry
    version: 0.8.4
    sha: 42a69ad6111a2b572cb41e0f3542d546386e841013cee7c45d705b61a15a87dd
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
    name: futures-lite
    version: 2.7.0
    sha: 28aadd44bf60a243dd4f49b467a5ff30fee9e4dbaed326795d433ffa8a561730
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
    name: generic-array
    version: 0.14.7
    sha: 85649ca51fd72272d7821adaf274ad91c288277713d9c18820d8499a7ff69e9a
  - kind: registry
    name: getrandom
    version: 0.2.17
    sha: ff2abc00be7fca6ebc474524697ae276ad847ad0a6b3faa4bcb027e9a4614ad0
  - kind: registry
    name: getrandom
    version: 0.4.4
    sha: 5f75376cdd048a779756122d303fbc591883b726d51683b0d6f681990d188f3f
  - kind: registry
    name: gettext-rs
    version: 0.8.0
    sha: 9df5e3fa8c077b15fdfa8ce130e2bc73d663b8aaa6d51b71421b8659980b1d80
  - kind: registry
    name: gettext-sys
    version: 0.27.1
    sha: 4b5791e9d85b4b04b80ba7bebfa072013d93867eb94110ffedab003d950ff892
  - kind: registry
    name: gif
    version: 0.14.2
    sha: ee8cfcc411d9adbbaba82fb72661cc1bcca13e8bba98b364e62b2dba8f960159
  - kind: registry
    name: gio
    version: 0.21.5
    sha: c5ff48bf600c68b476e61dc6b7c762f2f4eb91deef66583ba8bb815c30b5811a
  - kind: registry
    name: gio
    version: 0.22.11
    sha: 536990682bab3b8bf68a78d298ccae69702a114290b096edf2bec6eb2e4013b3
  - kind: registry
    name: gio-sys
    version: 0.21.5
    sha: 0071fe88dba8e40086c8ff9bbb62622999f49628344b1d1bf490a48a29d80f22
  - kind: registry
    name: gio-sys
    version: 0.22.11
    sha: b9c253490f9a475047f109bf6ccb68c407e9d186b7bfab01849188f4e669e669
  - kind: registry
    name: glib
    version: 0.21.5
    sha: 16de123c2e6c90ce3b573b7330de19be649080ec612033d397d72da265f1bd8b
  - kind: registry
    name: glib
    version: 0.22.11
    sha: c9c4cbf1972a07741ae5ce9b23a582a90efc69745fc713f8b037b8d962f604da
  - kind: registry
    name: glib-build-tools
    version: 0.22.8
    sha: f9871f38b67853c358b8190f77b9f878eb27d933a950f1045b244c4559a9f5f0
  - kind: registry
    name: glib-macros
    version: 0.21.5
    sha: cf59b675301228a696fe01c3073974643365080a76cc3ed5bc2cbc466ad87f17
  - kind: registry
    name: glib-macros
    version: 0.22.11
    sha: d4014e54e2049108c93cf278b64e89f490849402e09b455a25dfa2098cc35093
  - kind: registry
    name: glib-sys
    version: 0.21.5
    sha: 2d95e1a3a19ae464a7286e14af9a90683c64d70c02532d88d87ce95056af3e6c
  - kind: registry
    name: glib-sys
    version: 0.22.11
    sha: 8b01e8b94529c2698b98f765b887f1e001b76195c1e25d1139aa9336019e745d
  - kind: registry
    name: glib-unix
    version: 0.22.8
    sha: bc698e05c8483a899312f76b30b8d6d59e44f9e6ddf93a7487a6de34019b543d
  - kind: registry
    name: glib-unix-sys
    version: 0.22.9
    sha: 8644d8d71c4f25b27f775dc9bb4dcd69ff81de8614b23f16c2d7944c915e96ab
  - kind: registry
    name: glob
    version: 0.3.4
    sha: e4eba85ea1d0a966a983acd07deee566e67395d2d96b6fb39e62b5a833f1eb0b
  - kind: registry
    name: gobject-sys
    version: 0.21.5
    sha: 2dca35da0d19a18f4575f3cb99fe1c9e029a2941af5662f326f738a21edaf294
  - kind: registry
    name: gobject-sys
    version: 0.22.9
    sha: 07595c9ba696bd9819cb6a8df39f08078f3dd679508fe052dd558492c2053834
  - kind: registry
    name: gweather-sys
    version: 4.8.0
    sha: 5bd48d8a64d00703dc2a77efb2284c07192a1345d0162e0bc15488b55d577f0e
  - kind: registry
    name: hash32
    version: 0.2.1
    sha: b0c35f58762feb77d74ebe43bdbc3210f09be9fe6742234d573bacc26ed92b67
  - kind: registry
    name: hashbrown
    version: 0.17.2
    sha: 735eaa21a6a5ffb2e84362faaeb90c05ba8e19797ca30428478cb6ea3a4921bc
  - kind: registry
    name: heapless
    version: 0.7.17
    sha: cdc6457c0eb62c71aac4bc17216026d8410337c4126773b9c5daba343f17964f
  - kind: registry
    name: heck
    version: 0.5.0
    sha: 2304e00983f87ffb38b55b444b5e3b60a884b5d30c0fca7d82fe33449bbe55ea
  - kind: registry
    name: hermit-abi
    version: 0.5.3
    sha: e17592d60ebacc7d5e169f4663c5f84f9161cc90328abcfe8456f41e4dfcb284
  - kind: registry
    name: hex
    version: 0.4.3
    sha: 7f24254aa9a54b5c858eaee2f5bccdb46aaf0e486a595ed5fd8f86ba55232a70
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
    version: 0.4.15
    sha: 27f864f10dfb56725ce5ce5472bc52252c8f93a4ab86327122cebf62c5f59a17
  - kind: registry
    name: icu_collections
    version: 2.4.0
    sha: fe090a42a0d3140fed8c63263ed1fecc02422cb2f4bfe55cd8de2de1b8e105dd
  - kind: registry
    name: icu_locale_core
    version: 2.4.0
    sha: 25d29b57c17c6528d0dc4c2141cfa2d08200465acb537a3909c8b9b8a4a984c0
  - kind: registry
    name: icu_normalizer
    version: 2.4.0
    sha: 404a3b8c486f205c87fe7f23ab6894d84a4ad76d6e4671ae1981ba7def87c599
  - kind: registry
    name: icu_normalizer_data
    version: 2.4.0
    sha: 20f0088bfb7441f7a37fa0c9e20cb1e9cba1cac6b9ce8cd2a6dc44294f8e8cbc
  - kind: registry
    name: icu_properties
    version: 2.4.0
    sha: 2ea83d991c56158f7cf898bf86436c1dfe7c07ee82fe88951f2695c9f37a379f
  - kind: registry
    name: icu_properties_data
    version: 2.4.0
    sha: b98f29af82d02b163fe50161388350e743bb3107cc8e8c2f7314cb505faddfcf
  - kind: registry
    name: icu_provider
    version: 2.4.0
    sha: 413099315636c588ee8f011190b329b971a09a8fae9d157e01dcae8379468514
  - kind: registry
    name: idna
    version: 1.1.0
    sha: 3b0875f23caa03898994f6ddc501886a45c7d3d62d04d2d90788d47be1b1e4de
  - kind: registry
    name: idna_adapter
    version: 1.2.2
    sha: cb68373c0d6620ef8105e855e7745e18b0d00d3bdb07fb532e434244cdb9a714
  - kind: registry
    name: image-webp
    version: 0.2.5
    sha: 7c8d2831f3eb9706eeac62164959a288f12c047a3c53b353c6c00d5d60eb5c7f
  - kind: registry
    name: imagesize
    version: 0.15.0
    sha: 65b27460c2c92b037f3f94c538ed9a3342f3fdf923606781629ccb35f82d042a
  - kind: registry
    name: indexmap
    version: 2.15.0
    sha: 79f7d9f3c5adb32b20c91a75e49ba642d67cf8a0c3df7432e685f2bfefa14b78
  - kind: registry
    name: inout
    version: 0.2.6
    sha: 3a580c13f0ffc335ef42dd3f6b1a41b726051c5e1656d9a3aa6fddb3c5dfbbf9
  - kind: registry
    name: itertools
    version: 0.13.0
    sha: 413ee7dfc52ee1a4949ceeb7dbc8a33f2d6c088194d9f922fb8318faf1f01186
  - kind: registry
    name: itoa
    version: 1.0.19
    sha: 3bd1574e617a9a6c1f8f8181bd7e841e1f20e4277607ef28945765188d6284d4
  - kind: registry
    name: jiff
    version: 1.1.1
    sha: 9d5393684dfd5427b4d4082e58d89fcbf1d7ed781ccb099fa4abd2274a77c2ec
  - kind: registry
    name: jiff-core
    version: 1.1.1
    sha: b1f918f02a7e79250969f68b51dd20caaf737427f9d48d66067690338cbce62c
  - kind: registry
    name: jiff-static
    version: 1.1.1
    sha: b59343d353d716f83000dd6cb7aad197cdb44001e4ada78d71f93d4e57bb851b
  - kind: registry
    name: jiff-tzdb
    version: 1.0.0
    sha: 12e71a1b68a875a44a33bb7a1dd84392cb77145a3367a552a3cfe6a4f5cf3afc
  - kind: registry
    name: jiff-tzdb-platform
    version: 1.0.0
    sha: dc65b284afcfa8f6cf189c7274c805505314a7ab975c60e1f548bff56525420e
  - kind: registry
    name: js-sys
    version: 0.3.107
    sha: 8dc09d2154098bbf4ef54eab6b117a3c24cbbffe94046b16ee6d6d4510584d3a
  - kind: registry
    name: jxl-bitstream
    version: 1.1.0
    sha: b480e752277e29eb4054f69546887a9b84656fe78c08f54ba5850ced98a378fe
  - kind: registry
    name: jxl-coding
    version: 1.0.1
    sha: cd972bcd125e776f1eb241ac50e39f956095a1c2770c64736c968f8946bd9a3c
  - kind: registry
    name: jxl-color
    version: 0.11.0
    sha: f316b1358c1711755b3ee8e8cb5c4a1dad12e796233088a7a513440782de80b2
  - kind: registry
    name: jxl-frame
    version: 0.13.3
    sha: 2d967c6fd669c7c01060b5022d8835fa82fd46b06ffc98b549f17600a097c2b3
  - kind: registry
    name: jxl-grid
    version: 0.6.2
    sha: 01671307879a033bfa52e6e8784b941aca770b3f3a7d33830b455b6844f793fb
  - kind: registry
    name: jxl-image
    version: 0.13.0
    sha: c5f752d62577c702a94dbbce4045caf08cb58639e8a4d56464b40ecf33ffe565
  - kind: registry
    name: jxl-jbr
    version: 0.2.1
    sha: e35d032bcec660647828527ff42c6f5776d2fd44b8357f9f6d9ac6dc07218e46
  - kind: registry
    name: jxl-modular
    version: 0.11.3
    sha: 2a2f045b24c738dd91d482be385512b512721ae08a671bd4b27bf1c47f215235
  - kind: registry
    name: jxl-oxide
    version: 0.12.6
    sha: d36c662923f47586880211f3bc7c0d83fb3a9b410d278c7bde93450748abeef3
  - kind: registry
    name: jxl-oxide-common
    version: 1.0.0
    sha: b62394c5021b3a9e7e0dbb2d639d555d019090c9946c39f6d3b09d390db4157b
  - kind: registry
    name: jxl-render
    version: 0.12.4
    sha: d34386bfdb6a19b5a30cc9beb4d475d537422c31ae8c39bb69640fcce3fcaf19
  - kind: registry
    name: jxl-threadpool
    version: 1.0.0
    sha: 25f15eb830aa77a7f21148d72e153562a26bfe570139bd4922eab1908dd499d3
  - kind: registry
    name: jxl-vardct
    version: 0.11.1
    sha: ce72a18c6d3a47172ab6c479be2bdb56f22066b5d7092663f03b4490820b4511
  - kind: registry
    name: kurbo
    version: 0.13.2
    sha: d81955189231c3ba88324091588384f55ff31b2b651958892675a852cc0237ed
  - kind: registry
    name: lazy_static
    version: 1.5.1
    sha: 20870f649af7073d53e38067b2a84312175d56ea15217e1b15bc83506ec50afb
  - kind: registry
    name: libc
    version: 0.2.192
    sha: 8cccbe505377e09edd634cc071be482879f2a2c6e8503a71693da34dba924308
  - kind: registry
    name: libgweather
    version: 4.8.0
    sha: 18dd39da07edc7e068f1b02da95d5813030343cfd94ae1f132d25695ba8e6c9f
  - kind: registry
    name: libloading
    version: 0.8.9
    sha: d7c4b02199fee7c5d21a5ae7d8cfa79a6ef5bb2fc834d6e9058e89c825efdc55
  - kind: registry
    name: libspa
    version: 0.10.1
    sha: 882f7427e7989dcc9d388b7f05c4630390a1d7696f9ffa469cd4a7a48f0b4c40
  - kind: registry
    name: libspa-sys
    version: 0.10.1
    sha: 3b6e17bdaf63ed0d5e4144022624032b41fd9733112e8c74ac26fc9bf1291924
  - kind: registry
    name: linux-raw-sys
    version: 0.12.1
    sha: 32a66949e030da00e8c7d4434b251670a91556f4144941d37452769c25d58a53
  - kind: registry
    name: litemap
    version: 0.8.3
    sha: 47d9d19d1d6efa0109d2f65ff4c85cddd50bd572e5a00127ab10987290bcefae
  - kind: registry
    name: locale_config
    version: 0.3.0
    sha: 08d2c35b16f4483f6c26f0e4e9550717a2f6575bcd6f12a53ff0c490a94a6934
  - kind: registry
    name: lock_api
    version: 0.4.14
    sha: 224399e74b87b5f3557511d98dff8b14089b3dadafcab6bb93eab67d3aace965
  - kind: registry
    name: log
    version: 0.4.35
    sha: 5d15f86d12da44cd8d4ec3c73984537eb7f4cadcb9776a575a0a8a05ca11005c
  - kind: registry
    name: malloc_buf
    version: 0.0.6
    sha: 62bb907fe88d54d8d9ce32a3cceab4218ed2f6b7d35617cafe9adf84e43919cb
  - kind: registry
    name: memchr
    version: 2.8.4
    sha: 4566d79b1fa17cb1520b5ec00f8d8865b2121b8e2e27a6ebbac504f45d86eb36
  - kind: registry
    name: memmap2
    version: 0.9.12
    sha: 6b0ca1155a9ecc25aa12e8313a119f32edf0255fea2f44839c4ac0a12b2ac157
  - kind: registry
    name: memoffset
    version: 0.9.1
    sha: 488016bfae457b036d996092f6cb448677611ce4449e970ceaf42695203f218a
  - kind: registry
    name: minimal-lexical
    version: 0.2.1
    sha: 68354c5c6bd36d73ff3feceb05efa59b6acb7626617f4962be322a825e61f79a
  - kind: registry
    name: miniz_oxide
    version: 0.8.9
    sha: 1fa76a2c86f704bdb222d66965fb3d63269ce38518b83cb0575fca855ebb6316
  - kind: registry
    name: miniz_oxide
    version: 0.9.1
    sha: b63fbc4a50860e98e7b2aa7804ded1db5cbc3aff9193adaff57a6931bf7c4b4c
  - kind: registry
    name: mio
    version: 1.2.6
    sha: 2cdc282e00476816b4c0672d24e3cbf09caf9fef4916d8910fd9ffcefaebdc0b
  - kind: registry
    name: nom
    version: 7.1.3
    sha: d273983c5a657a70a3e8f2a01329822f3b8c8172b73826411a55751e404a0a4a
  - kind: registry
    name: nom
    version: 8.0.0
    sha: df9761775871bdef83bee530e60050f7e54b1105350d6884eb0fb4f46c2f9405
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
    name: objc
    version: 0.2.7
    sha: 915b1b472bc21c53464d6c8461c9d3af805ba1ef837e1cac254428f4a77177b1
  - kind: registry
    name: objc-foundation
    version: 0.1.1
    sha: 1add1b659e36c9607c7aab864a76c7a4c2760cd0cd2e120f3fb8b952c7e22bf9
  - kind: registry
    name: objc_id
    version: 0.1.1
    sha: c92d4ddb4bd7b50d730c215ff871754d0da6b2178849f8a2a2ab69712d0c073b
  - kind: registry
    name: once_cell
    version: 1.21.4
    sha: 9f7c3e4beb33f85d45ae3e3a1792185706c8e16d043238c593331cc7cd313b50
  - kind: registry
    name: ordered-stream
    version: 0.2.1
    sha: 7e27344bab6bd370563c941d3bc338c1af8c6b93245abbe4a9a75f7c03a8c41f
  - kind: registry
    name: parking
    version: 2.2.1
    sha: f38d5652c16fde515bb1ecef450ab0f6a219d619a7274976324d5e377f7dceba
  - kind: registry
    name: percent-encoding
    version: 2.3.2
    sha: 9b4f627cb1b25917193a259e49bdad08f671f8d9708acfd5fe0a8c1455d87220
  - kind: registry
    name: pico-args
    version: 0.5.0
    sha: 5be167a7af36ee22fe3115051bc51f6e6c7054c9348e28deb4f49bd6f705a315
  - kind: registry
    name: pin-project-lite
    version: 0.2.19
    sha: f120c8d5021b34abd2f2ffd7ee96687cbcd6c54a3e68d86b6169f4a5cd480ffe
  - kind: registry
    name: pipewire
    version: 0.10.1
    sha: bde71084c4e25959d68f1ea54daa75e5ecdb338e5caf0b5510143b79baa32d5c
  - kind: registry
    name: pipewire-sys
    version: 0.10.1
    sha: 9ce653f53e63e5b93853218092ee9a8906a5d082c92f3f1db26316955dd63ce0
  - kind: registry
    name: pkg-config
    version: 0.3.34
    sha: f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548
  - kind: registry
    name: png
    version: 0.18.1
    sha: 60769b8b31b2a9f263dae2776c37b1b28ae246943cf719eb6946a1db05128a61
  - kind: registry
    name: polling
    version: 3.12.0
    sha: 7ef68681b8567f8908e84dbaf3e0ca8d6200671d9c4b6b791b6ced20341465bb
  - kind: registry
    name: polycool
    version: 0.4.0
    sha: 50596ddc09eb5ad5f75cacd40209568e66df71baf86e1499a0e99c4cff12a5a6
  - kind: registry
    name: portable-atomic
    version: 1.15.0
    sha: 05c8b63e8d9609db387f0324918f81d68fe27748f084ef092fb35954d0539a85
  - kind: registry
    name: portable-atomic-util
    version: 0.2.8
    sha: 10ab3eb7f3becc3a1cbc4f2c6f20267996cfc1a6467a873763411b136a122715
  - kind: registry
    name: postcard
    version: 1.2.0
    sha: 5431b3dcfdf6d1985c87d11f267a171c0dec0a8cd544c6727b747d36365f1fca
  - kind: registry
    name: potential_utf
    version: 0.1.6
    sha: d83eb9bc6d8e5cf568e7a1101d60ee05e81ed50ea106026f3d18deeb046d7661
  - kind: registry
    name: ppv-lite86
    version: 0.2.21
    sha: 85eae3c4ed2f50dcfe72643da4befc30deadb458a9b590d720cde2f2b1e97da9
  - kind: registry
    name: proc-macro-crate
    version: 3.5.0
    sha: e67ba7e9b2b56446f1d419b1d807906278ffa1a658a8a5d8a39dcb1f5a78614f
  - kind: registry
    name: proc-macro2
    version: 1.0.107
    sha: 985e7ec9bb745e6ce6535b544d84d6cd6f7ad8bd711c398938ae983b91a766d9
  - kind: registry
    name: qrcode
    version: 0.14.1
    sha: d68782463e408eb1e668cf6152704bd856c78c5b6417adaee3203d8f4c1fc9ec
  - kind: registry
    name: qrcode
    version: 0.15.0
    sha: ace1a365f55004297f2cf24acfd96d02966246ca423385273b58a7dc873ee14d
  - kind: registry
    name: quick-error
    version: 2.0.1
    sha: a993555f31e5a609f617c12db6250dedcac1b0a85076912c436e6fc9b2c8e6a3
  - kind: registry
    name: quick-xml
    version: 0.41.0
    sha: e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1
  - kind: registry
    name: quote
    version: 1.0.47
    sha: 1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001
  - kind: registry
    name: r-efi
    version: 7.2.0
    sha: 985ede7b27e96936c369ba18787c9178af0ef38d130792fc88e936242a7071c4
  - kind: registry
    name: rand
    version: 0.8.8
    sha: e058c7de0b26af77780c769414d6257830bb240f3c38477dbc2c16e5f54d6d4c
  - kind: registry
    name: rand_chacha
    version: 0.3.1
    sha: e6c10a63a0fa32252be49d21e7709d4d4baf8d231c2dbce1eaa8141b9b127d88
  - kind: registry
    name: rand_core
    version: 0.6.4
    sha: ec0be4795e2f6a28069bec0b5ff3e2ac9bafc99e6a9a7dc3547996c5c816922c
  - kind: registry
    name: raw-window-handle
    version: 0.6.2
    sha: 20675572f6f24e9e76ef639bc5552774ed45f1c30e2951e1e99c59888861c539
  - kind: registry
    name: regex
    version: 1.13.2
    sha: 9807af0e638c12e753aa1b4e601791bf2a8f71274023c8bbeec12fc149950857
  - kind: registry
    name: regex-automata
    version: 0.4.19
    sha: 41d60ef07df457506a0a1a2073112eb4aae5733dbd2813c3da77d1b0fd441158
  - kind: registry
    name: regex-syntax
    version: 0.8.12
    sha: d902046e6a28a1e4c3cab97258a0ce11e994903f01c2d97a9447a0b3df85f4f6
  - kind: registry
    name: resvg
    version: 0.51.0
    sha: 30b1d5d388d99fc4d575e4bb7c649638990e4468b1f4ac17ac6a92f974f96851
  - kind: registry
    name: rgb
    version: 0.8.53
    sha: 47b34b781b31e5d73e9fbc8689c70551fd1ade9a19e3e28cfec8580a79290cc4
  - kind: registry
    name: roxmltree
    version: 0.21.3
    sha: 4a9cd7b33b8883867a277a43930e18c9ba8a6e0c4950fddc95e4bab50609787a
  - kind: git
    commit: 8731bc2d45754957552a0726ea64838a2881d136
    repo: https://github.com/hanthor/rune-desktop
    query:
      rev: 8731bc2d45754957552a0726ea64838a2881d136
    name: rune-desktop
    version: 0.1.0
  - kind: registry
    name: rustc-hash
    version: 2.1.5
    sha: 2af34bff64b5830c0d8e220b4e63492bc310b6abc7a97cd7dd4e28899b98ffbf
  - kind: registry
    name: rustc_version
    version: 0.4.1
    sha: cfcb3a22ef46e85b45de6ee7e79d063319ebb6594faafcf1c225ea92ab6e9b92
  - kind: registry
    name: rustix
    version: 1.1.7
    sha: 78fc28619c8989d5a51b5e9d2aa50debdfbb0ede0659b117f31a1bf800072f51
  - kind: registry
    name: rustversion
    version: 1.0.23
    sha: cf54715a573b99ac80df0bc206da022bcd442c974952c7b9720069370852e21f
  - kind: registry
    name: scopeguard
    version: 1.2.0
    sha: 94143f37725109f92c262ed2cf5e59bce7498c01bcc1502d7b9afe439a4e9f49
  - kind: registry
    name: semver
    version: 1.0.28
    sha: 8a7852d02fc848982e0c167ef163aaff9cd91dc640ba85e263cb1ce46fae51cd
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
    name: serde_repr
    version: 0.1.21
    sha: 8d3b1629de253c70a0508c3899572da79ca359fdab27c7920ff00406df418906
  - kind: registry
    name: serde_spanned
    version: 1.1.3
    sha: 9c187e0a369471c550af028cba56d4f4fa2a489ad28151ae95a4d340a2a8b782
  - kind: registry
    name: sha-crypt
    version: 0.5.0
    sha: 88e79009728d8311d42d754f2f319a975f9e38f156fd5e422d2451486c78b286
  - kind: registry
    name: sha2
    version: 0.10.9
    sha: a7507d819769d01a365ab707794a4084392c824f54a7a6a7862f8c3d0892b283
  - kind: registry
    name: sha2
    version: 0.11.3
    sha: 820083d430c52864bf834423fc988cbcf61685d6f9d22a765a64e3f6cfe3521c
  - kind: registry
    name: shlex
    version: 1.3.0
    sha: 0fda2ff0d084019ba4d7c6f371c95d8fd75ce3524c3cb8fb653a3023f6323e64
  - kind: registry
    name: shlex
    version: 2.0.1
    sha: f8fadd59c855ef2080decdef8ff161eb6661b86933c9d82e5ba29dc602a55aba
  - kind: registry
    name: signal-hook-registry
    version: 1.4.9
    sha: e8688983a5d291cd2220e0f2823aa7b29a2c221ae7066b5815408ea3a3808a34
  - kind: registry
    name: simd-adler32
    version: 0.3.10
    sha: 3a219298ac11a56ea9a6d2120044824d6f01aeb034955e7af7bc16858527deea
  - kind: registry
    name: simplecss
    version: 0.2.2
    sha: 7a9c6883ca9c3c7c90e888de77b7a5c849c779d25d74a1269b0218b14e8b136c
  - kind: registry
    name: siphasher
    version: 1.0.5
    sha: 54b968a05db2b6e4775083dace666558c5ebb5fce602385006c48dfe8d68454e
  - kind: registry
    name: slab
    version: 0.4.12
    sha: 0c790de23124f9ab44544d7ac05d60440adc586479ce501c1d6d7da3cd8c9cf5
  - kind: registry
    name: smallvec
    version: 1.16.7
    sha: a45c9b37f353e2af7d6d19bee9af91fb0c46dec0cdf92fa014e882ee916cb56b
  - kind: registry
    name: socket2
    version: 0.6.7
    sha: 6c82ecb6d3ec0fdcb95f7888314ae961077031c05fb6977ed0f27dab5433f17b
  - kind: registry
    name: spin
    version: 0.9.9
    sha: 3763264f6b73151db08c50ff20d7d8a0b8796e021cdea7ceedad07b80155fa0e
  - kind: registry
    name: stable_deref_trait
    version: 1.2.1
    sha: 6ce2be8dc25455e1f91df71bfa12ad37d7af1092ae736f3a6cd0e37bc7810596
  - kind: registry
    name: strict-num
    version: 0.1.1
    sha: 6637bab7722d379c8b41ba849228d680cc12d0a45ba1fa2b48f2a30577a06731
  - kind: registry
    name: subtle
    version: 2.6.1
    sha: 13c2bddecc57b384dee18652358fb23172facb8a2c51ccc10d74c157bdea3292
  - kind: registry
    name: svgtypes
    version: 0.16.2
    sha: 9f12b12995e3638c70618c1facb1ce65302f6a6f706b675f07c58a5d7391120e
  - kind: registry
    name: syn
    version: 2.0.119
    sha: 872831b642d1a07999a962a351ed35b955ea2cfc8f3862091e2a240a84f17297
  - kind: registry
    name: syn
    version: 3.0.10
    sha: 4ae9ccbea3a7b0b09443036490c8f34a8b1b760fd345e5c0dae0aac718faea79
  - kind: registry
    name: synstructure
    version: 0.14.0
    sha: 901704edd0dfe137f1987838ee4f259e4e063c31371bdb423f7ae38ec6f77f02
  - kind: registry
    name: system-deps
    version: 7.0.8
    sha: 396a35feb67335377e0251fcbc1092fc85c484bd4e3a7a54319399da127796e7
  - kind: registry
    name: system-deps
    version: 9.0.1
    sha: db551ad38aac61d5e0343e0eeeb0163be3115c4e23b6a025959570ee0c03c67d
  - kind: registry
    name: target-lexicon
    version: 0.13.5
    sha: adb6935a6f5c20170eeceb1a3835a49e12e19d792f6dd344ccc76a985ca5a6ca
  - kind: registry
    name: temp-dir
    version: 0.1.16
    sha: 83176759e9416cf81ee66cb6508dbfe9c96f20b8b56265a39917551c23c70964
  - kind: registry
    name: tempfile
    version: 3.27.0
    sha: 32497e9a4c7b38532efcdebeef879707aa9f794296a4f0244f6f69e9bc8574bd
  - kind: registry
    name: thiserror
    version: 2.0.24
    sha: c21300cb2a837045128c2d4c73955e9e85128ad08d789c1b41c24ee1b116d8d6
  - kind: registry
    name: thiserror-impl
    version: 2.0.24
    sha: a34eeede7ab47a68da2c8682932c532f95f05d48040854615b1abea0beb3f2a1
  - kind: registry
    name: tiny-skia
    version: 0.12.0
    sha: 47ffee5eaaf5527f630fb0e356b90ebdec84d5d18d937c5e440350f88c5a91ea
  - kind: registry
    name: tiny-skia-path
    version: 0.12.0
    sha: edca365c3faccca67d06593c5980fa6c57687de727a03131735bb85f01fdeeb9
  - kind: registry
    name: tinystr
    version: 0.8.5
    sha: abc840c238154d58f9e86b2792261edfde565a17696e1cda1a449de27979801a
  - kind: registry
    name: tokio
    version: 1.55.0
    sha: ecb21a858e7bdbe77dd1bc4a733743458aa1264d26f127ee7de297c57de2af1e
  - kind: registry
    name: toml
    version: 1.2.3+spec-1.1.0
    sha: 26b1f26e9485c1fa43ee89fe76e9f3fb9e2e52bb227f8594b4d687496b83d073
  - kind: registry
    name: toml_datetime
    version: 1.1.3+spec-1.1.0
    sha: 173f25c883cd2176a2d8212155638c0a60d484a9d84546d270866f40f56b6e49
  - kind: registry
    name: toml_edit
    version: 0.25.22+spec-1.1.0
    sha: 6b9e2f174230a9e221833335599d494f42b5888d57ba05bad4ea1eea52708a79
  - kind: registry
    name: toml_parser
    version: 1.1.7+spec-1.1.0
    sha: 0bb28d6e049a9766c3bd91a8326e6179f5b132dec87906bb97018ef7a2f3431a
  - kind: registry
    name: toml_writer
    version: 1.2.0+spec-1.1.0
    sha: 009dbb7700f11c55ef83aebbe4c0e9cf1f1ac0844bd8d6f00dc38f302026e13a
  - kind: registry
    name: tracing
    version: 0.1.45
    sha: 9261c4c33832b1ab2d4467efefbcb48b616461db0bc85dbbb398ef8058d71e77
  - kind: registry
    name: tracing-attributes
    version: 0.1.32
    sha: a1bf18edb3c3149ac77584ae2b04ad490ff938f9acf35a61296cf105509fef64
  - kind: registry
    name: tracing-core
    version: 0.1.37
    sha: 35ce68ad442924d0ecb5b35745e9f6c4acff2825ebb76cfccafacef9eed5315f
  - kind: registry
    name: typenum
    version: 1.20.1
    sha: b6f5e870be6c3b371b77fe0ee0bafb859fa4964b4404c27de1d380043c4dda20
  - kind: registry
    name: uds_windows
    version: 1.2.1
    sha: f2f6fb2847f6742cd76af783a2a2c49e9375d0a111c7bef6f71cd9e738c72d6e
  - kind: registry
    name: unicase
    version: 2.10.0
    sha: 357cc3acc6a036009fd6c973ed009037c732d60d0b4f6c673e9041497482a28f
  - kind: registry
    name: unicode-ident
    version: 1.0.27
    sha: a2c754d6c33795a1c324727428e5a7dedb5b06195f9890bdbcba760d3e246563
  - kind: registry
    name: unicode-width
    version: 0.2.3
    sha: ca718471876992059f251e33aafc334346ada08042b7661dd1fe313a9bced557
  - kind: registry
    name: url
    version: 2.5.9
    sha: f00cd2407bb42c0ef17be88d4cf020f5cceffd121665bac9b8b9493a369b3b1a
  - kind: registry
    name: usvg
    version: 0.51.0
    sha: df9fda038c83cfdaa2e872e0ca3256df6e5c31961285e316e642520c66d72074
  - kind: registry
    name: utf8_iter
    version: 1.1.0
    sha: af3bd9d3e571c26fcce9d033b87ea5ab061b8d2ffe9b7a5675d810d68f03edf0
  - kind: registry
    name: utf_types
    version: 1.0.0
    sha: 3a3b425286980a367278453f3b6d28cdcb134b574e5a35824a6ff5eebad50bb6
  - kind: registry
    name: uuid
    version: 1.30.0
    sha: 22fba122fa19a06b197404c06a270ca3f71336b6be37e3caacbb1f8060bd844b
  - kind: registry
    name: version-compare
    version: 0.2.2
    sha: 0d4a1f349e2ec5ca1ec3dcaa1baae4dac542a45b9d7ea1778f88ab1ed96e48c9
  - kind: registry
    name: version_check
    version: 0.9.5
    sha: 0b928f33d975fc6ad9f86c8f283853ad26bdd5b10b7f1542aa2fa15e2289105a
  - kind: registry
    name: wasi
    version: 0.11.1+wasi-snapshot-preview1
    sha: ccf3ec651a847eb01de73ccad15eb7d99f80485de043efb2f370cd654f4ea44b
  - kind: registry
    name: wasm-bindgen
    version: 0.2.130
    sha: a0181c14ddd6c7b8b0b0132a5f1ea2f32be0d893cd3ea97b6e3b28886b8a3d1c
  - kind: registry
    name: wasm-bindgen-macro
    version: 0.2.130
    sha: 6e931a02a39abdbf66966fc35902b5ed58344750a70885bed4ebb3d8eaf28ed9
  - kind: registry
    name: wasm-bindgen-macro-support
    version: 0.2.130
    sha: 2ca4b54280e455bd831e33a6b8e734baf432fe63fbc35c42ac14ce67a043a53a
  - kind: registry
    name: wasm-bindgen-shared
    version: 0.2.130
    sha: 3b1f9c3798725016c6ee5f2f57869ec0831e8bbc0ab0310a86e787e97f41389e
  - kind: registry
    name: wayland-backend
    version: 0.3.17
    sha: 38a91b4eaddff87b1cd1074985e3713da4af2c49742d1b356b2c01670a67a078
  - kind: registry
    name: wayland-client
    version: 0.31.15
    sha: e3c36a0f861ad76d0901f2800b46321410d9f73f2ea88aac0650d86c32688073
  - kind: registry
    name: wayland-protocols
    version: 0.32.13
    sha: 23d0c813de3daa2ed6520af85a3bd49b0e722a3078506899aa9686fea58dc4b6
  - kind: registry
    name: wayland-protocols-misc
    version: 0.3.12
    sha: 6e9567599ef23e09b8dad6e429e5738d4509dfc46b3b21f32841a304d16b29c8
  - kind: registry
    name: wayland-protocols-wlr
    version: 0.3.12
    sha: eb04e52f7836d7c7976c78ca0250d61e33873c34156a2a1fc9474828ec268234
  - kind: registry
    name: wayland-scanner
    version: 0.31.11
    sha: 338e30461b3a2b67d70eb30a6d89f8e0c93a833e07d2ae89085cd070c4a00ac0
  - kind: registry
    name: wayland-sys
    version: 0.31.11
    sha: d8eab23fefc9e41f8e841df4a9c707e8a8c4ed26e944ef69297184de2785e3be
  - kind: registry
    name: web-sys
    version: 0.3.107
    sha: d7d179596ff5ec0f6de4db64d54011bde6289cc49603d3a6e4ce3f329207ab88
  - kind: registry
    name: weezl
    version: 0.1.12
    sha: a28ac98ddc8b9274cb41bb4d9d4d5c425b6020c50c46f25559911905610b4a88
  - kind: registry
    name: winapi
    version: 0.3.9
    sha: 5c839a674fcd7a98952e593242ea400abe93992746761e38641405d28b00f419
  - kind: registry
    name: winapi-i686-pc-windows-gnu
    version: 0.4.0
    sha: ac3b87c63620426dd9b991e5ce0329eff545bccbbb34f3be09ff6fb6ab51b7b6
  - kind: registry
    name: winapi-x86_64-pc-windows-gnu
    version: 0.4.0
    sha: 712e227841d057c1ee1cd2fb22fa7e5a5461ae8e48fa2ca79ec42cfc1931183f
  - kind: registry
    name: windows-link
    version: 0.101.0
    sha: f4e57b2aae53a240c62b65069a63eaf8d5fa747f5d0d8e670c5210a98847bce4
  - kind: registry
    name: windows-link
    version: 0.2.1
    sha: f0805222e57f7521d6a62e36fa9163bc891acd422f971defe97d64e70d0a4fe5
  - kind: registry
    name: windows-sys
    version: 0.101.0
    sha: eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c
  - kind: registry
    name: windows-sys
    version: 0.61.2
    sha: ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc
  - kind: registry
    name: winnow
    version: 1.0.5
    sha: 8c3b93199df0ab874cdf0c6a94f0a0dc3423fe41f1cafb62b8bd7b1deb277aef
  - kind: registry
    name: writeable
    version: 0.6.4
    sha: 3ad82d2a33cdc9674dc7465672f271e096168fcdbe0f799d9e6db8c5892679dc
  - kind: registry
    name: xdg
    version: 3.0.0
    sha: 2fb433233f2df9344722454bc7e96465c9d03bff9d77c248f9e7523fe79585b5
  - kind: registry
    name: xkbcommon
    version: 0.9.0
    sha: a7a974f48060a14e95705c01f24ad9c3345022f4d97441b8a36beb7ed5c4a02d
  - kind: registry
    name: xkeysym
    version: 0.2.1
    sha: b9cc00251562a284751c9973bace760d86c0276c471b4be569fe6b068ee97a56
  - kind: registry
    name: yoke
    version: 0.8.4
    sha: 417ef3fcf6c300b7dbd25c85531a746931c02ad536f3cf4786ed1e88223340b3
  - kind: registry
    name: yoke-derive
    version: 0.8.4
    sha: ec8ebde2db3681e8c9980cc27822030e68752690ddfa9473e739aeb4dbde6d71
  - kind: registry
    name: zbus
    version: 6.12.0
    sha: fd203c4e2f4b1ab4d0f23aa334d6efccbddb6d2b749602c57cf8a851a8fdc28f
  - kind: registry
    name: zbus_macros
    version: 6.12.0
    sha: bb4adef236520c0d218d9fa3bb383b48298a1b7e4985adca4c1645abf30065c5
  - kind: registry
    name: zbus_utils
    version: 6.3.0
    sha: 3cdf7a966acbc1cdf6692f6c11bab4d3a014a0048f5c7bdd35cfe31a2be7c7b4
  - kind: registry
    name: zcheapstr
    version: 1.4.0
    sha: 2da34e7164b75d803c3197b86e6cf61b874106fbd472c5082575a8bc5fbd0907
  - kind: registry
    name: zerocopy
    version: 0.8.66
    sha: cba8a86aee14fc8cc6c208af60854b3d4ab7185a9a369a12c648faa2716ff42a
  - kind: registry
    name: zerocopy-derive
    version: 0.8.66
    sha: f89bca3b96ceb3cfcb4572790402f977442270d252b9a8504ebc258760c55f94
  - kind: registry
    name: zerofrom
    version: 0.1.8
    sha: 0ec05a11813ea801ff6d75110ad09cd0824ddba17dfe17128ea0d5f68e6c5272
  - kind: registry
    name: zerofrom-derive
    version: 0.1.8
    sha: f75b4683f6c7f45248d4d64056a24298c6281e0993356d7d1b4a1a962ef10d4a
  - kind: registry
    name: zeroize
    version: 1.9.2
    sha: 85ccff8a4805aba1eaa4cd4afcd49f7557dd2cf5fd79ffc37f8959466effc5aa
  - kind: registry
    name: zerotrie
    version: 0.2.5
    sha: 4ea269c3bd32f0a32c321907a2ae912ba6f4649bb0fc764a15627e99a7095a3f
  - kind: registry
    name: zerovec
    version: 0.11.9
    sha: f58a2799cfe9a1670c7ea8edbd52ef8edb93cb37a7f83bf31ba9e35d9dae6a40
  - kind: registry
    name: zerovec-derive
    version: 0.11.7
    sha: c3743ddbf47738d929cd1ae2e199d40d0162979dfe31aef8ae646d2bf00bf97a
  - kind: registry
    name: zlib-rs
    version: 0.6.10
    sha: 7e4ed0bf7436019eef56a2c8f4a7a7b420b63852ef94040b93a82877682feb14
  - kind: registry
    name: zmij
    version: 1.0.23
    sha: 29666d0abbfad1e3dc4dcf6144730dd3a3ab225bbbdac83319345b1b44ccfc1b
  - kind: registry
    name: zocket
    version: 0.3.0
    sha: be8eafa6d56f6eb4297814ce6df32f8a08a4f48a045e6afcc64704ef7c5cb291
  - kind: registry
    name: zoter
    version: 0.3.1
    sha: b726c9307cab4f40398255f35c4fcab7388ab2a842a1833cef0c33d25c7e35b8
  - kind: registry
    name: zruntime
    version: 0.3.1
    sha: e2cd8a3fd6e3ebdf7f59450972a15f22d86fb97c6e6b07b574f9c7391ec20e4f
  - kind: registry
    name: zune-core
    version: 0.5.6
    sha: 7a0c9618cb48dd637f299644aee840956c4e0a4c758e53740bed4f0a780c595a
  - kind: registry
    name: zune-jpeg
    version: 0.5.19
    sha: e39092388c778273591853da532df6a144145767ed5e4f7ab7c909e1bd59ca15
build-depends:
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/pkg-config.bst
- freedesktop-sdk.bst:components/git.bst

depends:
- tuna/tuna-desktop.bst
- gnome-build-meta.bst:core-deps/libgweather.bst
- freedesktop-sdk.bst:components/libxkbcommon.bst
- freedesktop-sdk.bst:components/wayland.bst
- freedesktop-sdk.bst:components/fontconfig.bst
- freedesktop-sdk.bst:components/vulkan-icd-loader.bst
# What Settings' Webcam panel runs: v4l2-ctl for the camera's controls, and
# gst-launch-1.0 (v4l2src) for the preview.
- freedesktop-sdk.bst:components/v4l-utils.bst
- freedesktop-sdk.bst:components/gstreamer.bst
- freedesktop-sdk.bst:components/gstreamer-plugins-base.bst
- freedesktop-sdk.bst:components/gstreamer-plugins-good.bst

config:
  build-commands:
  - |
    # tuna-desktop's own script, without a network: it checks that the
    # revisions match, puts both checkouts in runa/.deps and patches them.
    # Which patches the code needs changes from commit to commit.
    runa/setup runa-sources/rune runa-sources/rune-adwaita
    cd runa
    # runa/Cargo.toml asks for fat LTO in one codegen unit, and linking
    # even one program that way runs a build runner out of memory. Thin LTO
    # fits; one program at a time keeps the peak down.
    export CARGO_PROFILE_RELEASE_LTO=thin CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16
    cargo build --offline --frozen --release --bin runa-tuna
    cargo build --offline --frozen --release --bin tuna-settings

  install-commands:
  - |
    for bin in runa-tuna tuna-settings; do
      install -Dm0755 "runa/target/release/$bin" "%{install-root}%{bindir}/$bin"
    done
  - install -Dm0644 runa/data/tuna.desktop "%{install-root}%{datadir}/wayland-sessions/tuna.desktop"
  - |
    # Only in Runa's session; the GTK fallback keeps GNOME Settings alone.
    settings=runa/.deps/rune-adwaita/apps/tuna-settings
    install -Dm0644 $settings/data/org.tunaos.Settings.desktop \
      "%{install-root}%{datadir}/applications/org.tunaos.Settings.desktop"
    echo 'OnlyShowIn=Runa;' >> "%{install-root}%{datadir}/applications/org.tunaos.Settings.desktop"
    install -Dm0644 LICENSE "%{install-root}%{datadir}/licenses/runa-tuna/LICENSE"
    install -Dm0644 $settings/NOTICE.md "%{install-root}%{datadir}/licenses/runa-tuna/NOTICE.tuna-settings.md"
    # What polkit asks before the Disk Encryption page changes anything. The
    # condition goes once every pinned rune-adwaita has the file.
    policy=$settings/data/org.tunaos.settings.disk.policy
    if [ -f "$policy" ]; then
      install -Dm0644 "$policy" "%{install-root}%{datadir}/polkit-1/actions/org.tunaos.settings.disk.policy"
    fi
    # Sets cameras up again as they are connected, in Runa's session. Same
    # condition, for the Webcam panel.
    camera=$settings/data/org.tunaos.Settings.Camera.desktop
    if [ -f "$camera" ]; then
      install -Dm0644 "$camera" "%{install-root}%{sysconfdir}/xdg/autostart/org.tunaos.Settings.Camera.desktop"
    fi
