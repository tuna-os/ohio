# Tuna Desktop (tuna-os/tuna-desktop): the compositor, the GTK 4 shell, the
# session and the login screen that replace GNOME Shell in Ohio. Built from
# `main` and bumped by track-bst-sources; the crate list is regenerated from
# Cargo.lock by `bst source track` (cargo2). Take the ref from that command,
# not from `git describe`: git_repo counts the commits after the tag in its own
# way, so its number differs for the same commit. The install mirrors the upstream
# package recipe, packaging/arch/PKGBUILD `package()`, including the opt-in
# agent features (tuna-os/ohio#237); the agent quota meter (tuna-desktop#1919)
# arrives with the extension ports below.

kind: manual

sources:
- kind: git_repo
  url: github:tuna-os/tuna-desktop.git
  track: main
  ref: v1.0.0-beta.5-109-g27c6b1b18cdbeee28afc87228098d27e73397c92
# The noise cancellation model (tuna-desktop's docs/noise-cancellation.md).
# tuna-desktop's scripts/tuna-mic-model names the same commit and checksum, and
# fails the build when this file is another one.
- kind: remote
  url: github-raw:ceva-ip/DPDFNet/afa8292f3b8083c3daadd06dbcfe4ff877dd3172/optimized_inference/models/dpdfnet2_48khz_hr/weights.f32
  ref: cb7248b8fccbff7b32f254ec2ed0061e604514b2ccd98d997cd081a876424e7b
  filename: dpdfnet2_48khz_hr.f32
  directory: mic-model
- kind: cargo2
  url: crates:crates
  ref:
  - kind: registry
    name: acto
    version: 0.8.2
    sha: 598381761ee991bf2f1455f700380e2191fb370dc9df1ee764f348b7f089d8b6
  - kind: registry
    name: adler2
    version: 2.0.1
    sha: 320119579fcad9c21884f5c4861d16174d0e06250625266f50fe6898340abefa
  - kind: registry
    name: adler32furious
    version: 0.1.2
    sha: 5a7de6b57eacbfc41e2b56113b8ddc1e884ec7f65c10f8613d90923444f195bc
  - kind: registry
    name: aead
    version: 0.6.1
    sha: 1973cfbc1a2daf9cf550e74e1f088c28e7f7d8c1e1418fb6c9dc5184b7e84c99
  - kind: registry
    name: aes
    version: 0.9.4
    sha: fc0fc36d7440d015b45468ba08a21e80e056ebbd014c611c6298bb7503e04bd1
  - kind: registry
    name: aes-gcm
    version: 0.11.1
    sha: 7f2b8006a0c83f52b62ba44a97b58bf76fe2f70a329e588f67f89691d93d498f
  - kind: registry
    name: ahash
    version: 0.8.17
    sha: ee2b2e91eb5db869ce567ad25f44ac14e1e3d1017d9866214b4314c108909860
  - kind: registry
    name: aho-corasick
    version: 1.1.5
    sha: c982642fa9e8606056828ee9a8505737230110bb1099153c79efe865c59d12ba
  - kind: registry
    name: aligned
    version: 0.4.3
    sha: ee4508988c62edf04abd8d92897fca0c2995d907ce1dfeaf369dac3716a40685
  - kind: registry
    name: aligned-vec
    version: 0.6.4
    sha: dc890384c8602f339876ded803c97ad529f3842aba97f6392b3dba0dd171769b
  - kind: registry
    name: alloc-no-stdlib
    version: 2.0.4
    sha: cc7bb162ec39d46ab1ca8c77bf72e890535becd1751bb45f64c597edb4c8c6b3
  - kind: registry
    name: alloc-stdlib
    version: 0.2.4
    sha: 0e76a019e91224d279006ff972f1e984179a6e9feb050adba6ce8274aef23195
  - kind: registry
    name: android-activity
    version: 0.6.2
    sha: 39293b3bf2f082f97795562c97b34b3b0838d487ca06675fbb6756db721ffbaa
  - kind: registry
    name: android_system_properties
    version: 0.1.7
    sha: 204ddd8b860c1ff4b89d3cef1d23180caa4d0c34d34c9c2b009bc441ffb94d0f
  - kind: registry
    name: annotate-snippets
    version: 0.11.5
    sha: 710e8eae58854cdc1790fcb56cca04d712a17be849eeb81da2a724bf4bae2bc4
  - kind: registry
    name: anstream
    version: 1.0.1
    sha: 85c097ce94629611e0a15ef1078a2fe2ce3b4a0f4b44708e85eeb09dd5f188eb
  - kind: registry
    name: anstyle
    version: 1.0.15
    sha: 6c7a9e344b352bef7873e51ff425c2f90d5aa2a252db2b84289c93ff30beb3d7
  - kind: registry
    name: anstyle-parse
    version: 1.0.1
    sha: a0571a23d2188b4aae7adc1df454cc81d6232cf37674fa717ac119f6c74d0dc1
  - kind: registry
    name: anstyle-query
    version: 1.1.6
    sha: 76a5cf9d05ffa9c878c447b33b069605e890ebcd36d2761f86367873c2ecaa7f
  - kind: registry
    name: anstyle-wincon
    version: 3.0.12
    sha: 2c2d00c1b2d84cef823d89d4da02ad8ff1e76c969e029da990b40f16dc834221
  - kind: registry
    name: anyhow
    version: 1.0.105
    sha: 2cb931c189b85683d69a5cfad41d4d418671e1ac413dd209f3f2fc31e3cfd902
  - kind: registry
    name: anymap3
    version: 1.1.0
    sha: fb5dfbc6d8d2675589ccbe4d0fd61df2419075625f8c1a62325e718e2b0049f9
  - kind: registry
    name: appendlist
    version: 1.4.0
    sha: e149dc73cd30538307e7ffa2acd3d2221148eaeed4871f246657b1c3eaa1cbd2
  - kind: registry
    name: approx
    version: 0.4.0
    sha: 3f2a05fd1bd10b2527e20a2cd32d8873d115b8b39fe219ee25f42a8aca6ba278
  - kind: registry
    name: arbitrary
    version: 1.5.0
    sha: 3bc62ac97cc33321f50863d514c3bc38a453947a8f9e781137e47c7401020aed
  - kind: registry
    name: arc-swap
    version: 1.9.5
    sha: 84a22b5d51209f6de83d37a0b33d320acb8da88823e42a94c075140708f032a5
  - kind: registry
    name: archery
    version: 1.2.3
    sha: 33ca55ee147b1926dbea904f50fe4902494e97bc742205abbbf10c709e43815f
  - kind: registry
    name: arg_enum_proc_macro
    version: 0.3.4
    sha: 0ae92a5119aa49cdbcf6b9f893fe4e1d98b04ccbf82ee0584ad948a44a734dea
  - kind: registry
    name: array-init
    version: 2.1.0
    sha: 3d62b7694a562cdf5a74227903507c56ab2cc8bdd1f781ed5cb4cf9c9f810bfc
  - kind: registry
    name: arrayref
    version: 0.3.9
    sha: 76a2e8124351fda1ef8aaaa3bbd7ebbcb486bbcd4225aca0aa0d84bb2db8fecb
  - kind: registry
    name: arrayvec
    version: 0.7.9
    sha: 47a64a0fd06e123e9e3cf3ad01432af17dcab8185e8023edcf184fe696f9675d
  - kind: registry
    name: as-raw-xcb-connection
    version: 1.0.1
    sha: 175571dd1d178ced59193a6fc02dde1b972eb0bc56c892cde9beeceac5bf0f6b
  - kind: registry
    name: as-slice
    version: 0.2.1
    sha: 516b6b4f0e40d50dcda9365d53964ec74560ad4284da2e7fc97122cd83174516
  - kind: registry
    name: as_variant
    version: 1.3.0
    sha: 9dbc3a507a82b17ba0d98f6ce8fd6954ea0c8152e98009d36a40d8dcc8ce078a
  - kind: registry
    name: ashpd
    version: 0.14.3
    sha: b60a01f4fbcba6a522ec4d285893bd0ce36f5987a8b3bf636e6aeb2d2acdf8ac
  - kind: registry
    name: asn1-rs
    version: 0.7.2
    sha: b7f43a50ac4fdca5df8e885c21b835997f0a1cdee65494a6847694a98652d9d8
  - kind: registry
    name: asn1-rs-derive
    version: 0.6.0
    sha: 3109e49b1e4909e9db6515a30c633684d68cdeaa252f215214cb4fa1a5bfee2c
  - kind: registry
    name: asn1-rs-impl
    version: 0.2.0
    sha: 7b18050c2cd6fe86c3a76584ef5e0baf286d038cda203eb6223df2cc413565f7
  - kind: registry
    name: assign
    version: 1.1.1
    sha: 5f093eed78becd229346bf859eec0aa4dd7ddde0757287b2b4107a1f09c80002
  - kind: registry
    name: async-channel
    version: 2.5.0
    sha: 924ed96dd52d1b75e9c1a3e6275715fd320f5f9439fb5a4a11fa51f4221158d2
  - kind: registry
    name: async-fs
    version: 2.3.0
    sha: 2f319ad0f5af5f8636ef319f7402fabb05ebb7aedcefe74dc62364280c24a7a6
  - kind: registry
    name: async-io
    version: 2.7.0
    sha: a2e652d45e3db18e801f4895dee115f87caeffee0b3b991606756c2c8a950087
  - kind: registry
    name: async-lock
    version: 3.5.0
    sha: 0876700b0d007ad25d5508865a4259c3af9af6d296bf663a0d586d0bc3369f6f
  - kind: registry
    name: async-task
    version: 4.8.0
    sha: ba73fde82d895a41b0f864a3657264424d9804474e343edc5ca2a4a804218736
  - kind: registry
    name: async-trait
    version: 0.1.95
    sha: 1e479a42d1e9018dfd6bc42c7c719078ec5a9f697a53520cbdf076569af6fcf9
  - kind: registry
    name: async_io_stream
    version: 0.3.3
    sha: b6d7b9decdf35d8908a7e3ef02f64c5e9b1695e230154c0e8de3969142d9b94c
  - kind: registry
    name: atomic-polyfill
    version: 1.0.3
    sha: 8cf2bce30dfe09ef0bfaef228b9d414faaf7e563035494d7fe092dba54b300f4
  - kind: registry
    name: atomic-waker
    version: 1.1.2
    sha: 1505bd5d3d116872e7271a6d4e16d81d0c8570876c8de68093a09ac269d8aac0
  - kind: registry
    name: atomic_float
    version: 1.1.0
    sha: 628d228f918ac3b82fe590352cc719d30664a0c13ca3a60266fe02c7132d480a
  - kind: registry
    name: atomic_refcell
    version: 0.1.14
    sha: 21e4227379beff4205943696e6c3e0cd809bacdf3f0edd6e3dd153e2269571a4
  - kind: registry
    name: autocfg
    version: 1.5.2
    sha: 107d767ae7f210ff0fc54d5c3a5b82d419af40bac5d038cc0a8a85c1c9720d0c
  - kind: registry
    name: av-scenechange
    version: 0.14.1
    sha: 0f321d77c20e19b92c39e7471cf986812cbb46659d2af674adc4331ef3f18394
  - kind: registry
    name: av1-grain
    version: 0.2.5
    sha: 8cfddb07216410377231960af4fcab838eaa12e013417781b78bd95ee22077f8
  - kind: registry
    name: avif-serialize
    version: 0.8.9
    sha: e7178fe5f7d460b13895ebb9dcb28a3a6216d2df2574a0806cb51b555d297f38
  - kind: registry
    name: aws-lc-rs
    version: 1.20.0
    sha: 2dbbdc8722ddc7f6da71858a981715a41419aec33c97fee383567cece1b67ba8
  - kind: registry
    name: aws-lc-sys
    version: 0.48.0
    sha: 82ec955e13eec806cd038e664fd67b891ed5df90d973b525ce6b61464f0e2563
  - kind: registry
    name: backon
    version: 1.7.1
    sha: bb749c29d5eec277b9d87fa91883d43b3c11057adf8c4c6e1a257943ecbcdf9b
  - kind: registry
    name: base16ct
    version: 1.0.0
    sha: fd307490d624467aa6f74b0eabb77633d1f758a7b25f12bceb0b22e08d9726f6
  - kind: registry
    name: base64
    version: 0.22.1
    sha: 72b3254f16251a8381aa12e40e3c4d2f0199f8c6508fbecb9d91f575e0fbb8c6
  - kind: registry
    name: base64
    version: 0.23.1
    sha: ac07cdecf99051d9a5238b80f35af32cdeba5b336e55d957b318b50137e18da5
  - kind: registry
    name: base64ct
    version: 1.8.3
    sha: 2af50177e190e07a26ab74f8b1efbfe2ef87da2116221318cb1c2e82baf7de06
  - kind: registry
    name: bindgen
    version: 0.72.1
    sha: 993776b509cfb49c750f11b8f07a46fa23e0a1386ffc01fb1e7d343efc387895
  - kind: registry
    name: bit-vec
    version: 0.9.1
    sha: b71798fca2c1fe1086445a7258a4bc81e6e49dcd24c8d0dd9a1e57395b603f51
  - kind: registry
    name: bit_field
    version: 0.10.4
    sha: cb2907cc03d08cdb1c6724ad0670ce67c4a71e1c45a6d7635224011714cfc4b1
  - kind: registry
    name: bitflags
    version: 1.3.2
    sha: bef38d45163c2f1dde094a7dfd33ccf595c92905c8f8f4fdc18d06fb1037718a
  - kind: registry
    name: bitflags
    version: 2.13.2
    sha: 3ded4057c258ba199e2d26386d3af3780957ecaee6c4ef4041c6b4b8b97c0b06
  - kind: registry
    name: bitstream-io
    version: 4.10.0
    sha: 7eff00be299a18769011411c9def0d827e8f2d7bf0c3dbf53633147a8867fd1f
  - kind: registry
    name: blake3
    version: 1.8.9
    sha: 68fe79e887dd9b3d00ffb29973ff39df3d99b81e6fefbde49636989bd56264d6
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
    version: 0.12.3
    sha: 43e7eabd7bc4da18c621ff9b7b3c6709f373bc4894616cdc37a72d4cf98b5e88
  - kind: registry
    name: block-padding
    version: 0.4.2
    sha: 710f1dd022ef4e93f8a438b4ba958de7f64308434fa6a87104481645cc30068b
  - kind: registry
    name: block2
    version: 0.5.1
    sha: 2c132eebf10f5cad5289222520a4a058514204aed6d791f1cf4fe8088b82d15f
  - kind: registry
    name: block2
    version: 0.6.2
    sha: cdeb9d870516001442e364c5220d3574d2da8dc765554b4a617230d33fa58ef5
  - kind: registry
    name: blocking
    version: 1.7.0
    sha: a70e4329df6cb94385eed412ec92375c3cdd8a6e502493d1229b6414e4036dfa
  - kind: registry
    name: brotli-decompressor
    version: 5.0.3
    sha: 3a32acac15fe1967bc3986b2a6347dffc965602354ea6f450ad07e8bfd253583
  - kind: registry
    name: bs58
    version: 0.5.1
    sha: bf88ba1141d185c399bee5288d850d63b8369520c1eafc32a0430b5b6c287bf4
  - kind: registry
    name: bstr
    version: 1.14.0
    sha: a680398c10c7bc0488067c4612226ea905a85f607134b69f3068d505d58c4214
  - kind: registry
    name: built
    version: 0.8.1
    sha: 5c0e531d93d39c34eef561e929e8a7f86d77a5af08aac4f6d6e39976c51858e9
  - kind: registry
    name: bumpalo
    version: 3.20.4
    sha: 87a0cf66fd1eb2fb7b822cb78370d82303750809bc6ba855f3f58e517d3238db
  - kind: registry
    name: bytemuck
    version: 1.25.2
    sha: 95832e849adfb21180ccb6826a99da14e5d266ae5c2e668e1602cf234f153797
  - kind: registry
    name: bytemuck_derive
    version: 1.12.1
    sha: 6a1f896587b6f2c069c73d2f0913e2d590c3990285cd2f0b6aa02b786b4c679c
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
    name: cairo-rs
    version: 0.22.11
    sha: 62bf7f026ae17fe688938438ec1da2b69f69832f1428a17258f6ee9a7f6e1815
  - kind: registry
    name: cairo-sys-rs
    version: 0.22.9
    sha: ee548131103ad8f698c6725669647b9c757b3b66992dd6a026037596417bee21
  - kind: registry
    name: calloop
    version: 0.13.0
    sha: b99da2f8558ca23c71f4fd15dc57c906239752dd27ff3c00a1d56b685b7cbfec
  - kind: registry
    name: calloop
    version: 0.14.5
    sha: 43b32313e937c8721c9d17ee9bf60699a6402b4b7c2cb6ac1bee0ffcaa4b4e5e
  - kind: registry
    name: calloop-wayland-source
    version: 0.3.0
    sha: 95a66a987056935f7efce4ab5668920b5d0dac4a7c99991a67395f13702ddd20
  - kind: registry
    name: cbc
    version: 0.2.1
    sha: ce2dc9ee5f88d11e0beb842c88b33c8a5cf0d1329c4b19494af42b07dbfe8896
  - kind: registry
    name: cbor-core
    version: 0.10.1
    sha: e9f70473b5194d5f6e3c271dc6d0f63f6b17cc5d004af959e9ed0be8c1dadcdb
  - kind: registry
    name: cc
    version: 1.16.0
    sha: 7739e4728d64ba8d226aaa7b43327ae0f9c96845bd55e846e2611132900b3be4
  - kind: registry
    name: cesu8
    version: 1.1.0
    sha: 6d43a04d8753f35258c91f8ec639f792891f748a1edbd759cf1dcea3382ad83c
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
    name: cfg_aliases
    version: 0.2.2
    sha: f079e83a288787bcd14a6aea84cee5c87a67c5a3e660c30f557a3d24761b3527
  - kind: registry
    name: cgmath
    version: 0.18.0
    sha: 1a98d30140e3296250832bbaaff83b27dcd6fa3cc70fb6f1f3e5c9c0023b5317
  - kind: registry
    name: chacha20
    version: 0.10.2
    sha: 65c35e4b699c7e15ccbe7ee35c005e4fc0a278d22238a2857e6ce2dadeda1b06
  - kind: registry
    name: chacha20poly1305
    version: 0.11.0
    sha: 9b89e1c441e926b9c82a8d023f6e1b7ae0adcfaa7d621814e4d60789bac751cb
  - kind: registry
    name: chrono
    version: 0.4.46
    sha: 5431821880927e54cba8ee9780c01a498b96e7ae3e8fc9916bdd85c073c1e8cb
  - kind: registry
    name: cipher
    version: 0.5.3
    sha: 45b4c992923b8e9b6bbf40cbc26a6e531c07c128d8baf2ec9ff67fddbfaf88b5
  - kind: registry
    name: clang-sys
    version: 1.9.1
    sha: 157a8ba7b480713b56f4c09fd13fc3e0a22a5dfab8097ba61cbc5feef950788a
  - kind: registry
    name: clap
    version: 4.6.10
    sha: 50066ca966813ca8957ee15361752f19424a8ff620dbe9c8993d9f99d99b04b3
  - kind: registry
    name: clap_builder
    version: 4.6.10
    sha: a0ed97c96ef4efb3cc84e09fa388df4463e7cc3224ec38d7b1d9e45749333590
  - kind: registry
    name: clap_derive
    version: 4.6.9
    sha: b4c174f11f949b9ca8c60580925e282b9cbd5454750e506f08648b2038080cd7
  - kind: registry
    name: clap_lex
    version: 1.1.2
    sha: e0921b3876b3a1df8a1c9f912e7f94342458022c2e84288015893d83c4d62a79
  - kind: registry
    name: cmake
    version: 0.1.58
    sha: c0f78a02292a74a88ac736019ab962ece0bc380e3f977bf72e376c5d78ff0678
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
    name: colorchoice
    version: 1.0.6
    sha: 8f7f11958434c85b6efac08f8299dc08bd263184ce080232e2168940cda4368e
  - kind: registry
    name: combine
    version: 4.6.10
    sha: 4975c25ba6a0c525b83d1595ce81a38c8fdfe494c9d54a16d4b5509c57f8dc22
  - kind: registry
    name: concurrent-queue
    version: 2.5.0
    sha: 4ca0197aee26d1ae37445ee532fefce43251d24cc7c166799f4d46817f1d3973
  - kind: registry
    name: const-oid
    version: 0.10.3
    sha: be95d4a884358a21a199689323c29e9256b4a1b315e22f183d155422041d3a9a
  - kind: registry
    name: const-oid
    version: 0.9.6
    sha: c2459377285ad874054d797f3ccebf984978aa39129f6eafde5cdc8315b612f8
  - kind: registry
    name: const_panic
    version: 0.2.17
    sha: 9603f79528ece8163c496f8932121cb36cfe46259e9c907bb3d8205139d7caa3
  - kind: registry
    name: constant_time_eq
    version: 0.6.2
    sha: 144e7f1de087984240b7816d47f698b414979faa6f40839c5b86d6bd47db57b7
  - kind: registry
    name: convert_case
    version: 0.10.0
    sha: 633458d4ef8c78b72454de2d54fd6ab2e60f9e02be22f3c6104cdc8a4e0fceb9
  - kind: registry
    name: cookie
    version: 0.18.4
    sha: 6d1051564d50bd034562c2205b1757823903e6bdf5f9cc4b0bb1d3d757889010
  - kind: registry
    name: cookie-factory
    version: 0.3.3
    sha: 9885fa71e26b8ab7855e2ec7cae6e9b380edff76cd052e07c683a0319d51b3a2
  - kind: registry
    name: cookie_store
    version: 0.22.1
    sha: 15b2c103cf610ec6cae3da84a766285b42fd16aad564758459e6ecf128c75206
  - kind: registry
    name: cordyceps
    version: 0.3.5
    sha: 5b9ab7e0ca1d179628fa0172b2b97203c7fa0cd81be2448bd446fb9559ca9261
  - kind: registry
    name: core-foundation
    version: 0.10.1
    sha: b2a6cd9ae233e7f62ba4e9353e81a88df7fc8a5987b8d445b4d90c879bd156f6
  - kind: registry
    name: core-foundation
    version: 0.9.4
    sha: 91e195e091a93c46f7102ec7818a2aa394e1e1771c3ab4825963fa03e45afb8f
  - kind: registry
    name: core-foundation-sys
    version: 0.8.7
    sha: 773648b94d0e5d620f64f280777445740e61fe701025087ec8b57f45c791888b
  - kind: registry
    name: core-graphics
    version: 0.23.2
    sha: c07782be35f9e1140080c6b96f0d44b739e2278479f64e02fdab4e32dfd8b081
  - kind: registry
    name: core-graphics-types
    version: 0.1.3
    sha: 45390e6114f68f718cc7a830514a96f903cccd70d02a8f6d9f643ac4ba45afaf
  - kind: registry
    name: core_detect
    version: 1.0.0
    sha: 7f8f80099a98041a3d1622845c271458a2d73e688351bf3cb999266764b81d48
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
    version: 0.3.2
    sha: 792875f53bfca91efff5671af88fdc4e2522c9f2252002f23045316c3aaaba4f
  - kind: registry
    name: crc32fast
    version: 1.5.6
    sha: fd9ae8fcb3ea71b0b26338b4ffb13006bb175de8fd07921089a906ce7e5e6945
  - kind: registry
    name: critical-section
    version: 1.2.0
    sha: 790eea4361631c5e7d22598ecd5723ff611904e3344ce8720784c93e3d83d40b
  - kind: registry
    name: crossbeam-deque
    version: 0.8.8
    sha: 622f3fc73690be383c7214310406f28a90e6edeadc3cea882f9d71e495b9711a
  - kind: registry
    name: crossbeam-epoch
    version: 0.9.21
    sha: dc74980687109a3b14c72fd458107bf0baa1da1a1a805e178d15501ba9b86d9d
  - kind: registry
    name: crossbeam-utils
    version: 0.8.23
    sha: a31eee39dddec8330830986fcd7625edb5a24ec90ea038215273bbc3adb08ac6
  - kind: registry
    name: crunchy
    version: 0.2.4
    sha: 460fbee9c2c2f33933d720630a6a0bac33ba7053db5344fac858d4b8952d77d5
  - kind: registry
    name: crypto-common
    version: 0.1.7
    sha: 78c8292055d1c1df0cce5d180393dc8cce0abec0a7102adb6c7b1eef6016d60a
  - kind: registry
    name: crypto-common
    version: 0.2.2
    sha: ce6e4c961d6cd6c9a86db418387425e8bdeaf05b3c8bc1411e6dca4c252f1453
  - kind: registry
    name: ctr
    version: 0.10.1
    sha: baaca1c4b237092596f64d571e9db6ce4109c4ef9742e27590f1709594461f21
  - kind: registry
    name: ctutils
    version: 0.4.9
    sha: 46e5308b8efe0682b61acf9a49226e64aadfad52dfe9d6e21566550b0bc3ae13
  - kind: registry
    name: cursor-icon
    version: 1.2.0
    sha: f27ae1dd37df86211c42e150270f82743308803d90a6f6e6651cd730d5e1732f
  - kind: registry
    name: curve25519-dalek
    version: 4.1.4
    sha: 00ec63202285a38b173f6a32e4d8accb41002d00329bffad4e59b9f2741dc8e2
  - kind: registry
    name: curve25519-dalek
    version: 5.1.1
    sha: 6c9d0676e79dd3ef3a892be92b0f85c903a7a26b8ddd51f6af3eee884bfcdb57
  - kind: registry
    name: curve25519-dalek-derive
    version: 0.1.1
    sha: f46882e17999c6cc590af592290432be3bce0428cb0d5f8b6715e4dc7b383eb3
  - kind: registry
    name: dashmap
    version: 6.2.1
    sha: e6361d5c062261c78a176addb82d4c821ae42bed6089de0e12603cd25de2059c
  - kind: registry
    name: data-encoding
    version: 2.11.1
    sha: 4583a4551df46e2792f82ceeac45e850d2e2d5debba0b91f102385cda5b11f06
  - kind: registry
    name: data-encoding-macro
    version: 0.1.21
    sha: c6a127ecbb3c4632e1525380e04c0c3fcf8dcb44d32a79ea290d8a36906edcd8
  - kind: registry
    name: data-encoding-macro-internal
    version: 0.1.19
    sha: c54e03a951783e8b327515db3f2a2fd0e3bed362a96b066f341ce66ed49b4ead
  - kind: registry
    name: data-url
    version: 0.3.2
    sha: be1e0bca6c3637f992fc1cc7cbc52a78c1ef6db076dbf1059c4323d6a2048376
  - kind: registry
    name: date_header
    version: 1.0.5
    sha: 0c03c416ed1a30fbb027ef484ba6ab6f80e1eada675e1a2b92fd673c045a1f1d
  - kind: registry
    name: der
    version: 0.7.10
    sha: e7c1832837b905bbfb5101e07cc24c8deddf52f93225eee6ead5f4d63d53ddcb
  - kind: registry
    name: der
    version: 0.8.3
    sha: 6a996a108feb8b427a6e12fcf6af4aa83409b79d72c15337d7741368131ee004
  - kind: registry
    name: der-parser
    version: 10.0.0
    sha: 07da5016415d5a3c4dd39b11ed26f915f52fc4e0dc197d87908bc916e51bc1a6
  - kind: registry
    name: deranged
    version: 0.5.9
    sha: 9e9de72ce2ad1f90dc62fa25f0f430ef85eb4b0d8fa0be4f30373bc40a21d28e
  - kind: registry
    name: derive_more
    version: 2.1.1
    sha: d751e9e49156b02b44f9c1815bcb94b984cdcc4396ecc32521c739452808b134
  - kind: registry
    name: derive_more-impl
    version: 2.1.1
    sha: 799a97264921d8623a957f6c3b9011f3b5492f557bbb7a5a19b7fa6d06ba8dcb
  - kind: registry
    name: diatomic-waker
    version: 0.2.3
    sha: ab03c107fafeb3ee9f5925686dbb7a73bc76e3932abb0d2b365cb64b169cf04c
  - kind: registry
    name: digest
    version: 0.10.7
    sha: 9ed9a281f7bc9b7576e61468ba615a66a5c8cfdff42420a70aa82701a3b1e292
  - kind: registry
    name: digest
    version: 0.11.3
    sha: f1dd6dbb5841937940781866fa1281a1ff7bd3bf827091440879f9994983d5c2
  - kind: registry
    name: dispatch
    version: 0.2.0
    sha: bd0c93bb4b0c6d9b77f4435b0ae98c24d17f1c45b2ff844c6151a07256ca923b
  - kind: registry
    name: dispatch2
    version: 0.3.1
    sha: 1e0e367e4e7da84520dedcac1901e4da967309406d1e51017ae1abfb97adbd38
  - kind: registry
    name: displaydoc
    version: 0.2.7
    sha: c6232dd377dcc64799954cbd3a9bb882e9cdc1308ccd87b1c098f1fb2eaf82a8
  - kind: registry
    name: dlib
    version: 0.5.3
    sha: ab8ecd87370524b461f8557c119c405552c396ed91fc0a8eec68679eab26f94a
  - kind: registry
    name: dlopen2
    version: 0.8.2
    sha: 5e2c5bd4158e66d1e215c49b837e11d62f3267b30c92f1d171c4d3105e3dc4d4
  - kind: registry
    name: document-features
    version: 0.2.12
    sha: d4b8a88685455ed29a21542a33abd9cb6510b6b129abadabdcef0f4c55bc8f61
  - kind: registry
    name: downcast-rs
    version: 1.2.1
    sha: 75b325c5dbd37f80359721ad39aca5a29fb04c89279657cffdda8736d0c0b9d2
  - kind: registry
    name: dpi
    version: 0.1.2
    sha: d8b14ccef22fc6f5a8f4d7d768562a182c04ce9a3b3157b91390b52ddfdf1a76
  - kind: registry
    name: drm
    version: 0.14.1
    sha: 80bc8c5c6c2941f70a55c15f8d9f00f9710ebda3ffda98075f996a0e6c92756f
  - kind: registry
    name: drm-ffi
    version: 0.9.1
    sha: 51a91c9b32ac4e8105dec255e849e0d66e27d7c34d184364fb93e469db08f690
  - kind: registry
    name: drm-fourcc
    version: 2.2.0
    sha: 0aafbcdb8afc29c1a7ee5fbe53b5d62f4565b35a042a662ca9fecd0b54dae6f4
  - kind: registry
    name: drm-sys
    version: 0.8.1
    sha: ecc8e1361066d91f5ffccff060a3c3be9c3ecde15be2959c1937595f7a82a9f8
  - kind: registry
    name: dunce
    version: 1.0.5
    sha: 92773504d58c093f6de2459af4af33faa518c13451eb8f2b5698ed3d36e7c813
  - kind: registry
    name: easyfft
    version: 0.4.2
    sha: 767e39eef2ad8a3b6f1d733be3ec70364d21d437d06d4f18ea76ce08df20b75f
  - kind: registry
    name: ed25519
    version: 2.2.3
    sha: 115531babc129696a58c64a4fef0a8bf9e9698629fb97e9e40767d235cfbcd53
  - kind: registry
    name: ed25519
    version: 3.0.0
    sha: 29fcf32e6c73d1079f83ab4d782de2d81620346a5f38c6237a86a22f8368980a
  - kind: registry
    name: ed25519-dalek
    version: 2.2.0
    sha: 70e796c081cee67dc755e1a36a0a172b897fab85fc3f6bc48307991f64e4eca9
  - kind: registry
    name: ed25519-dalek
    version: 3.0.0
    sha: 6ebaa1a2bf1290ab3bfe5a7b771d050ebffab2711c19a81691c683a5144a25de
  - kind: registry
    name: either
    version: 1.19.0
    sha: 0e9c71c2167ca323c882b99918929403426e2373ea17242ff5653e0d5e1058be
  - kind: registry
    name: embedded-io
    version: 0.4.0
    sha: ef1a6892d9eef45c8fa6b9e0086428a2cca8491aca8f787c534a3d6d0bcb3ced
  - kind: registry
    name: embedded-io
    version: 0.6.1
    sha: edd0f118536f44f5ccd48bcb8b111bdc3de888b58c74639dfb034a357d0f206d
  - kind: registry
    name: encoding_rs
    version: 0.8.44
    sha: 89253175e704ab869b04f9db224d38630e0211a53841a79181deae0889e169f5
  - kind: registry
    name: endi
    version: 1.1.1
    sha: 66b7e2430c6dff6a955451e2cfc438f09cea1965a9d6f87f7e3b90decc014099
  - kind: registry
    name: enum-assoc
    version: 1.5.0
    sha: 52c6ee4845339f9e0485d1634de7c009a89b38ad3aafa87cdba74d93259fdd97
  - kind: registry
    name: enumflags2
    version: 0.7.12
    sha: 1027f7680c853e056ebcec683615fb6fbbc07dbaa13b4d5d9442b146ded4ecef
  - kind: registry
    name: enumflags2_derive
    version: 0.7.12
    sha: 67c78a4d8fdf9953a5c9d458f9efe940fd97a0cab0941c075a813ac594733827
  - kind: registry
    name: equator
    version: 0.4.2
    sha: 4711b213838dfee0117e3be6ac926007d7f433d7bbe33595975d4190cb07e6fc
  - kind: registry
    name: equator-macro
    version: 0.4.2
    sha: 44f23cf4b44bfce11a86ace86f8a73ffdec849c9fd00a386a53d278bd9e81fb3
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
    name: exr
    version: 1.74.3
    sha: cb29d0be702adf92c645d9b2f93472906ba83d400e59f98adb3770ce5c18c2f6
  - kind: registry
    name: eyeball
    version: 0.8.8
    sha: d93bd0ebf93d61d6332d3c09a96e97975968a44e19a64c947bde06e6baff383f
  - kind: registry
    name: eyeball-im
    version: 0.9.1
    sha: 4a565cc1ccb357945f66fb4c611de621c3b4cfe8ad58adcd53936f5501312f36
  - kind: registry
    name: fastrand
    version: 2.5.0
    sha: da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223
  - kind: registry
    name: fax
    version: 0.2.7
    sha: caf1079563223d5d59d83c85886a56e586cfd5c1a26292e971a0fa266531ac5a
  - kind: registry
    name: fdeflate
    version: 0.3.7
    sha: 1e6853b52649d4ac5c0bd02320cddc5ba956bdb407c4b75a2c6b75bf51500f8c
  - kind: registry
    name: fearless_simd
    version: 1.4.0
    sha: f01f72121f35ff82c86494a151be666e9f76c6614e4b30a98db901247630d908
  - kind: registry
    name: fiat-crypto
    version: 0.2.9
    sha: 28dea519a9695b9977216879a3ebfddf92f1c08c05d984f8996aecd6ecdc811d
  - kind: registry
    name: fiat-crypto
    version: 0.3.0
    sha: 64cd1e32ddd350061ae6edb1b082d7c54915b5c672c389143b9a63403a109f24
  - kind: registry
    name: field-offset
    version: 0.3.8
    sha: ad8997c5852f91b33ca373ba3682ce7bb3f17e42f92b801a138cd9ecec0b596c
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
    name: fixedbitset
    version: 0.5.9
    sha: 5905ec755cc8386d7928353e4d356d2be3e89e81e5ca01fe630a1ca4d08dc175
  - kind: registry
    name: flate2
    version: 1.2.0
    sha: 975a0ab832310b6b56696e262b2e54af2f39ef6bdf51a5b82a2f559d5e3986c7
  - kind: registry
    name: float-cmp
    version: 0.9.0
    sha: 98de4bbd547a563b716d8dfa9aad1cb19bfab00f4fa09a6a4ed21dbcf44ce9c4
  - kind: registry
    name: fnv
    version: 1.0.7
    sha: 3f9eec918d3f24069decb9af1554cad7c880e2da24a9afd88aca000531ab82c1
  - kind: registry
    name: foldhash
    version: 0.2.0
    sha: 77ce24cb58228fbb8aa041425bb1050850ac19177686ea6e0f41a70416f56fdb
  - kind: registry
    name: foreign-types
    version: 0.5.0
    sha: d737d9aa519fb7b749cbc3b962edcf310a8dd1f4b67c91c4f83975dbdd17d965
  - kind: registry
    name: foreign-types-macros
    version: 0.2.4
    sha: ea5190182e6915eb873ddbc16e23b711b6eb1f9c00a0d0a3a91b5f6228475225
  - kind: registry
    name: foreign-types-shared
    version: 0.3.1
    sha: aa9a19cbb55df58761df49b23516a86d432839add4af60fc256da840f66ed35b
  - kind: registry
    name: form_urlencoded
    version: 1.2.3
    sha: afa489199eaffb1211795df1c6236ce1ad0d41a6fa45250add73e3b02420f06e
  - kind: registry
    name: freedesktop-desktop-entry
    version: 0.8.4
    sha: 42a69ad6111a2b572cb41e0f3542d546386e841013cee7c45d705b61a15a87dd
  - kind: registry
    name: fuser
    version: 0.23.0
    sha: 312abb68756e6f68014cc95c1399eb559fc3d737b86aa42932b816d08a47c7a8
  - kind: registry
    name: futures
    version: 0.3.34
    sha: 9a31d2a3fbaaeb2af2368bbdd904aa8e812d3c04a1ee10d3171f52d556e5d0a3
  - kind: registry
    name: futures-buffered
    version: 0.2.14
    sha: 1bf9d35e4228d3bef48dfd0ceb615166ee3eb869a5bfc1923d7d47340a1e5684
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
    name: futures-sink
    version: 0.3.34
    sha: 1944426bf7d03f1d14f708785e4b33efd750b36d48a157b836b3efc15ede8e1d
  - kind: registry
    name: futures-task
    version: 0.3.34
    sha: cd417de3d1d015fc3bfd2b1ea46dfc7bab72ef86f1cc7cc9c78e728b34a6d1fd
  - kind: registry
    name: futures-util
    version: 0.3.34
    sha: 0d50a92467f8ba5dd6e3ee5d4bd04d73ab2e4e1c44474a0674821dfce14b79bc
  - kind: registry
    name: gbm
    version: 0.18.0
    sha: ce852e998d3ca5e4a97014fb31c940dc5ef344ec7d364984525fd11e8a547e6a
  - kind: registry
    name: gbm-sys
    version: 0.4.0
    sha: c13a5f2acc785d8fb6bf6b7ab6bfb0ef5dad4f4d97e8e70bb8e470722312f76f
  - kind: registry
    name: gdk-pixbuf
    version: 0.22.11
    sha: aabb44971913eb9f7bf6747f6e88889386007d8ce8cfd1ca2735751b664e7079
  - kind: registry
    name: gdk-pixbuf-sys
    version: 0.22.9
    sha: 9d5209294ba3775f9b650bf78bfadeba4332089f2329b3e2f6ce0a4957a45bff
  - kind: registry
    name: gdk4
    version: 0.11.5
    sha: e77c579bac9eff8b84c0625d5f533da6d69988c063062fe92c2e955ede8f28eb
  - kind: registry
    name: gdk4-sys
    version: 0.11.5
    sha: 3eff6238a30c1f198fb3c8d3d445fa7faf211d11d9075af0772e6e0ca32ae001
  - kind: registry
    name: gdk4-x11
    version: 0.11.5
    sha: 519725adee2c62e6ae4cc39e2ec9137b04f0c894f1c673ce17ab8753850534a3
  - kind: registry
    name: gdk4-x11-sys
    version: 0.11.5
    sha: cbf4849da10d077290e2bb8805278a0afd980af7928fbbb5a915821eb4b2b099
  - kind: registry
    name: generator
    version: 0.8.17
    sha: 9fea034181078c31c063a33da129bf8e36b8f9fbcf1441f5136e9c627a4c99a4
  - kind: registry
    name: generic-array
    version: 0.14.7
    sha: 85649ca51fd72272d7821adaf274ad91c288277713d9c18820d8499a7ff69e9a
  - kind: registry
    name: generic_singleton
    version: 0.5.3
    sha: ab6e923c8e978e57cf63e2e200ca967d1d20f0ea2662b28f6d4e11c44aa6ab16
  - kind: registry
    name: gethostname
    version: 1.1.0
    sha: 1bd49230192a3797a9a4d6abe9b3eed6f7fa4c8a8a4947977c6f80025f92cbd8
  - kind: registry
    name: getrandom
    version: 0.2.17
    sha: ff2abc00be7fca6ebc474524697ae276ad847ad0a6b3faa4bcb027e9a4614ad0
  - kind: registry
    name: getrandom
    version: 0.3.4
    sha: 899def5c37c4fd7b2664648c28120ecec138e4d395b459e5ca34f9cce2dd77fd
  - kind: registry
    name: getrandom
    version: 0.4.4
    sha: 5f75376cdd048a779756122d303fbc591883b726d51683b0d6f681990d188f3f
  - kind: registry
    name: gettext-rs
    version: 0.8.0
    sha: 9df5e3fa8c077b15fdfa8ce130e2bc73d663b8aaa6d51b71421b8659980b1d80
  - kind: registry
    name: gettext-rs
    version: 0.9.0
    sha: e2e3f1878b8f6a5e40c08523d0450e9fa158fec184775363b4da84bfe5366075
  - kind: registry
    name: gettext-sys
    version: 0.27.1
    sha: 4b5791e9d85b4b04b80ba7bebfa072013d93867eb94110ffedab003d950ff892
  - kind: registry
    name: ghash
    version: 0.6.0
    sha: 2eecf2d5dc9b66b732b97707a0210906b1d30523eb773193ab777c0c84b3e8d5
  - kind: registry
    name: gif
    version: 0.14.2
    sha: ee8cfcc411d9adbbaba82fb72661cc1bcca13e8bba98b364e62b2dba8f960159
  - kind: registry
    name: gio
    version: 0.22.11
    sha: 536990682bab3b8bf68a78d298ccae69702a114290b096edf2bec6eb2e4013b3
  - kind: registry
    name: gio-sys
    version: 0.22.11
    sha: b9c253490f9a475047f109bf6ccb68c407e9d186b7bfab01849188f4e669e669
  - kind: registry
    name: gl
    version: 0.14.0
    sha: a94edab108827d67608095e269cf862e60d920f144a5026d3dbcfd8b877fb404
  - kind: registry
    name: gl_generator
    version: 0.14.0
    sha: 1a95dfc23a2b4a9a2f5ab41d194f8bfda3cabec42af4e39f08c339eb2a0c124d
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
    version: 0.22.11
    sha: d4014e54e2049108c93cf278b64e89f490849402e09b455a25dfa2098cc35093
  - kind: registry
    name: glib-sys
    version: 0.22.11
    sha: 8b01e8b94529c2698b98f765b887f1e001b76195c1e25d1139aa9336019e745d
  - kind: registry
    name: glob
    version: 0.3.4
    sha: e4eba85ea1d0a966a983acd07deee566e67395d2d96b6fb39e62b5a833f1eb0b
  - kind: registry
    name: gloo-timers
    version: 0.4.1
    sha: a4460540da666acdb5722b2a62ac47d18f627fcfc0c728d04dc7226b3f6d40a7
  - kind: registry
    name: gobject-sys
    version: 0.22.9
    sha: 07595c9ba696bd9819cb6a8df39f08078f3dd679508fe052dd558492c2053834
  - kind: registry
    name: graphene-rs
    version: 0.22.8
    sha: eb856b9c558971c3f13ab692358926da710b046932a4e087aedcc35b040d7dff
  - kind: registry
    name: graphene-sys
    version: 0.22.9
    sha: 97842c7543828f98aa5583aa54fcda28aa84fa2b0f8c556142177f7bbb638057
  - kind: registry
    name: gsk4
    version: 0.11.5
    sha: eee23d7425c5281ec5a2f40f7b69384aac66c15861d990d248e9d9c9368be464
  - kind: registry
    name: gsk4-sys
    version: 0.11.5
    sha: 27900c92e47df410bbe43b51818104051e3409da43fb88547a41c0bafddfd39c
  - kind: registry
    name: gstreamer
    version: 0.25.4
    sha: f4237e2066a25ecb7e54be6c066409e30615920265b9799b8d560ef8ac9857c6
  - kind: registry
    name: gstreamer-app
    version: 0.25.2
    sha: 97f8ae9238c2352398dcc084de28df3f7099af216ac6c160b52318d23f25c010
  - kind: registry
    name: gstreamer-app-sys
    version: 0.25.4
    sha: 0798b8aef6694341d40bb81edc759f8979b896b59f9f0f45d8cfa3bb7bf2e743
  - kind: registry
    name: gstreamer-base
    version: 0.25.4
    sha: 17cbd8f59586a369c40d4b0d2f3a61cf9e9287b3cf5503cdcd8e7c5faa99265e
  - kind: registry
    name: gstreamer-base-sys
    version: 0.25.4
    sha: 3b05f77bfd76b5afee6b29c27dae19eaf5018b5cf8d0d17520f3de44c6385c32
  - kind: registry
    name: gstreamer-sys
    version: 0.25.4
    sha: 436d9532847489a8285d57b8c3670762c12a18f777fdc2ab159b52e0e6f521b9
  - kind: registry
    name: gtk4
    version: 0.11.5
    sha: e0f8226c94dd0b65ba2e8fcd8ff402d380e890f6e5a6488e652a0158e827b9bf
  - kind: registry
    name: gtk4-layer-shell
    version: 0.9.0
    sha: cc070e72e5e2cf5deab2adc68b7c8cd759ca99b4f9044a6578c84001cf7f9db0
  - kind: registry
    name: gtk4-layer-shell-sys
    version: 0.7.0
    sha: 58f38ce9d3abb33f7a37567b713fca1d6a6ed9d7751e96a62b48795a93ca9e38
  - kind: registry
    name: gtk4-macros
    version: 0.11.5
    sha: eb906c98f0b4cc9002594e337e83f40492aa6dca22c97242f13be5b046c5f338
  - kind: registry
    name: gtk4-session-lock
    version: 0.5.0
    sha: 8558775b0be6d14d425556ad6b4d4228355f9e32ae7057c5f205a1bafaf7609d
  - kind: registry
    name: gtk4-session-lock-sys
    version: 0.5.0
    sha: b2849d3f27f0517d3562432ef022cc2172038e0f8b4f3ad1b823912922a7d5a9
  - kind: registry
    name: gtk4-sys
    version: 0.11.5
    sha: bd14af0137f269bdecee73404157d2a852f9651af7d68bd1023d3b8b914a14c3
  - kind: registry
    name: gweather-sys
    version: 4.8.0
    sha: 5bd48d8a64d00703dc2a77efb2284c07192a1345d0162e0bc15488b55d577f0e
  - kind: registry
    name: h2
    version: 0.4.21
    sha: b634322c4924093fe6a6e05ecbe5717cd3c6014934455f4ae8e5cf14ba3264a8
  - kind: registry
    name: half
    version: 2.7.1
    sha: 6ea2d84b969582b4b1864a92dc5d27cd2b77b622a8d79306834f1be5ba20d84b
  - kind: registry
    name: hash32
    version: 0.2.1
    sha: b0c35f58762feb77d74ebe43bdbc3210f09be9fe6742234d573bacc26ed92b67
  - kind: registry
    name: hashbrown
    version: 0.14.5
    sha: e5274423e17b7c9fc20b6e7e208532f9b19825d82dfd615708b70edd83df41f1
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
    version: 0.3.9
    sha: d231dfb89cfffdbc30e7fc41579ed6066ad03abda9e567ccafae602b97ec5024
  - kind: registry
    name: hermit-abi
    version: 0.5.3
    sha: e17592d60ebacc7d5e169f4663c5f84f9161cc90328abcfe8456f41e4dfcb284
  - kind: registry
    name: hex
    version: 0.4.3
    sha: 7f24254aa9a54b5c858eaee2f5bccdb46aaf0e486a595ed5fd8f86ba55232a70
  - kind: registry
    name: hickory-proto
    version: 0.26.4
    sha: 927c672dc4fd1e4b7cfcb7b751fe1d5766638080b8d243b78165ef660c2061e7
  - kind: registry
    name: hkdf
    version: 0.13.0
    sha: 4aaa26c720c68b866f2c96ef5c1264b3e6f473fe5d4ce61cd44bbe913e553018
  - kind: registry
    name: hmac
    version: 0.13.0
    sha: 6303bc9732ae41b04cb554b844a762b4115a61bfaa81e3e83050991eeb56863f
  - kind: registry
    name: hpke
    version: 0.15.3
    sha: 3b4701beb608543585b5bfe6bb8e8b3cad9ed9164146917f438d40bd02878b38
  - kind: registry
    name: html5ever
    version: 0.39.0
    sha: 46a1761807faccc9a19e86944bbf40610014066306f96edcdedc2fb714bcb7b8
  - kind: registry
    name: http
    version: 1.6.0
    sha: a07dc2d082802d1782faa5b3c8ac252f3a4fc89f51e76c3f37dc2d1a5b857c05
  - kind: registry
    name: http-auth
    version: 0.1.10
    sha: 150fa4a9462ef926824cf4519c84ed652ca8f4fbae34cb8af045b5cbcaf98822
  - kind: registry
    name: http-body
    version: 1.1.0
    sha: ca2a8f2913ee65f60facd6a5905613afaa448497a0230cc41ce022d93290bc2c
  - kind: registry
    name: http-body-util
    version: 0.1.5
    sha: 23169fe34a5fbcdd3f3862e78fb9b6fccd5f02a6dc6f732547005d45631ce71c
  - kind: registry
    name: httparse
    version: 1.10.1
    sha: 6dbf3de79e51f3d586ab4cb9d5c3e2c14aa28ed23d180cf89b4df0454a69cc87
  - kind: registry
    name: httpdate
    version: 1.0.4
    sha: 62d75c6c4b2ce8385bdbe2bd2355b3df6a50f75d42b18d460d05c6e094c025b3
  - kind: registry
    name: hybrid-array
    version: 0.4.16
    sha: bddab54b28b8a2c2c8b5c976a5a325b3f166910cf5b0f64f0a415e9317072a89
  - kind: registry
    name: hyper
    version: 1.13.1
    sha: 0b4103e2402359816f712c8d94e2258d6a1af36030e67bdec27448b22526eb0c
  - kind: registry
    name: hyper-rustls
    version: 0.27.11
    sha: 9c0534eaceb2efbacd90cfc1e9263d6b58a94340cafa4f0c3f093181ff5826a1
  - kind: registry
    name: hyper-util
    version: 0.1.22
    sha: 94af64f0498600fb68aac31ebe9a148489f3f12b989fc22072be2b82368e268a
  - kind: registry
    name: iana-time-zone
    version: 0.1.65
    sha: e31bc9ad994ba00e440a8aa5c9ef0ec67d5cb5e5cb0cc7f8b744a35b389cc470
  - kind: registry
    name: iana-time-zone-haiku
    version: 0.1.2
    sha: f31827a206f56af32e590ba56d5d2d085f558508192593743f16b2306495269f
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
    name: identity-hash
    version: 0.1.0
    sha: dfdd7caa900436d8f13b2346fe10257e0c05c1f1f9e351f4f5d57c03bd5f45da
  - kind: registry
    name: idna
    version: 1.1.0
    sha: 3b0875f23caa03898994f6ddc501886a45c7d3d62d04d2d90788d47be1b1e4de
  - kind: registry
    name: idna_adapter
    version: 1.2.2
    sha: cb68373c0d6620ef8105e855e7745e18b0d00d3bdb07fb532e434244cdb9a714
  - kind: registry
    name: image
    version: 0.25.10
    sha: 85ab80394333c02fe689eaf900ab500fbd0c2213da414687ebf995a65d5a6104
  - kind: registry
    name: image-webp
    version: 0.2.5
    sha: 7c8d2831f3eb9706eeac62164959a288f12c047a3c53b353c6c00d5d60eb5c7f
  - kind: registry
    name: imagesize
    version: 0.15.0
    sha: 65b27460c2c92b037f3f94c538ed9a3342f3fdf923606781629ccb35f82d042a
  - kind: registry
    name: imbl
    version: 7.1.0
    sha: 0f57620c9602ad7ade7ff5ab28d93b44d1de60fa7950e5f361ddeb2993af109e
  - kind: registry
    name: imbl-sized-chunks
    version: 0.2.0
    sha: 2a0813be332553f857953298749fa19549e8b61b80589757c29b4e2a804fa9c6
  - kind: registry
    name: imgref
    version: 1.12.3
    sha: 6e44b0a4eaa4c82f441d50a963f2d5f05a787240aeee097597033e72accfd22f
  - kind: registry
    name: indexmap
    version: 2.15.0
    sha: 79f7d9f3c5adb32b20c91a75e49ba642d67cf8a0c3df7432e685f2bfefa14b78
  - kind: registry
    name: inout
    version: 0.2.6
    sha: 3a580c13f0ffc335ef42dd3f6b1a41b726051c5e1656d9a3aa6fddb3c5dfbbf9
  - kind: registry
    name: input
    version: 0.9.1
    sha: fbdc09524a91f9cacd26f16734ff63d7dc650daffadd2b6f84d17a285bd875a9
  - kind: registry
    name: input-sys
    version: 1.19.0
    sha: 36eee07d8e02bd95bf52b2e642cf13d33701b94c6e4b04fbf1d1fb07e9cb19e7
  - kind: registry
    name: interpolate_name
    version: 0.2.4
    sha: c34819042dc3d3971c46c2190835914dfbe0c3c13f61449b2997f4e9722dfa60
  - kind: registry
    name: io-lifetimes
    version: 1.0.11
    sha: eae7b9aee968036d54dce06cebaefd919e4472e753296daccd6d344e3e2df0c2
  - kind: registry
    name: ipconfig
    version: 0.3.5
    sha: 7abb1e07b0e8d30f90c5555a8201d19176373d6a6bad988f7a44bbe89d3877b8
  - kind: registry
    name: ipnet
    version: 2.12.3
    sha: 007d6e6b91097094791302ccc6cd0588e0700ddac5c6829035bcd71eff4dc433
  - kind: registry
    name: iroh
    version: 1.7.0
    sha: 1a77268a1eee8cc08d4379f5ec1fb141ed801e8d3b002cd2eaa339505dcb0359
  - kind: registry
    name: iroh-base
    version: 1.7.0
    sha: ab0fb09314c5b9f360363d7442fd8c0369e77f47bd47e8db9351e2cfd81a079e
  - kind: registry
    name: iroh-dns
    version: 1.7.0
    sha: 1659d8230cca099eab268c83c681249f7c7d982574c4c8dbc8745ef02c9f858a
  - kind: registry
    name: iroh-mdns-address-lookup
    version: 0.6.1
    sha: c7e00b132891c9cfad726fb437b62315e722949d409717b6c7dcb535e9f24112
  - kind: registry
    name: iroh-metrics
    version: 1.0.3
    sha: e136dab0f56d67ae1e8e4de75f84e271b6b2ccf0cdbed1be79936783247c1590
  - kind: registry
    name: iroh-metrics-derive
    version: 1.0.1
    sha: 1ae5f0c4405d1fbc9fb16ff422ca40620e93dc36c30ecaba0c2aee3992b7bd48
  - kind: registry
    name: iroh-relay
    version: 1.7.0
    sha: 36c6094088fb626a7019c419a4fff6ee53d99aeab06146d3df173ec2c5e962aa
  - kind: registry
    name: is_terminal_polyfill
    version: 1.70.2
    sha: a6cb138bb79a146c1bd460005623e142ef0181e3d0219cb493e02f7d08a35695
  - kind: registry
    name: itertools
    version: 0.13.0
    sha: 413ee7dfc52ee1a4949ceeb7dbc8a33f2d6c088194d9f922fb8318faf1f01186
  - kind: registry
    name: itertools
    version: 0.14.0
    sha: 2b192c782037fadd9cfa75548310488aabdbf3d2da73885b31bd0abd03351285
  - kind: registry
    name: itertools
    version: 0.15.0
    sha: 8b4baf93f58d4425749ca49a51c50ebab072c5df6994d08fed93541c331481dc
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
    name: jni
    version: 0.21.1
    sha: 1a87aa2bb7d2af34197c04845522473242e1aa17c12f4935d5856491a7fb8c97
  - kind: registry
    name: jni
    version: 0.22.5
    sha: 4248e6ad2d64f22d2571c2797765524dd5b54edb4fa77179bdee2130d85baf34
  - kind: registry
    name: jni-macros
    version: 0.22.5
    sha: 672258ce91341391d5c8d2cea722d54890592df5f63c388d8316d01814fb38f9
  - kind: registry
    name: jni-sys
    version: 0.3.1
    sha: 41a652e1f9b6e0275df1f15b32661cf0d4b78d4d87ddec5e0c3c20f097433258
  - kind: registry
    name: jni-sys
    version: 0.4.1
    sha: c6377a88cb3910bee9b0fa88d4f42e1d2da8e79915598f65fb0c7ee14c878af2
  - kind: registry
    name: jni-sys-macros
    version: 0.4.1
    sha: 38c0b942f458fe50cdac086d2f946512305e5631e720728f2a61aabcd47a6264
  - kind: registry
    name: jobserver
    version: 0.1.36
    sha: a1cd2b3c7d559deea925c21c9ec750b70fccb124d77d9d66bdaad54796a61be2
  - kind: registry
    name: js-sys
    version: 0.3.108
    sha: 33915f1f0a132c7128a9498205a2a52446ad796544e3e3b95dda059c48b7a849
  - kind: registry
    name: js_int
    version: 0.2.2
    sha: d937f95470b270ce8b8950207715d71aa8e153c0d44c6684d59397ed4949160a
  - kind: registry
    name: js_option
    version: 0.2.0
    sha: c7dd3e281add16813cf673bf74a32249b0aa0d1c8117519a17b3ada5e8552b3c
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-bitstream
    version: 1.1.0
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-coding
    version: 1.0.1
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-color
    version: 0.11.0
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-frame
    version: 0.13.3
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-grid
    version: 0.6.2
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-image
    version: 0.13.0
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-jbr
    version: 0.2.1
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-modular
    version: 0.11.3
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-oxide
    version: 0.12.6
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-oxide-common
    version: 1.0.0
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-render
    version: 0.12.4
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-threadpool
    version: 1.0.0
  - kind: git
    commit: 50092d2a0fe61731de96b50004ebc5b1d7a76a7b
    repo: https://github.com/hanthor/jxl-oxide
    query:
      rev: 50092d2
    name: jxl-vardct
    version: 0.11.1
  - kind: registry
    name: keccak
    version: 0.2.4
    sha: 28996985e93b439ec41d932c04b414f8cdfacc0d6b7e98814eee1fe68f1eceb8
  - kind: registry
    name: kem
    version: 0.3.0
    sha: 01737161ba802849cfd486b5bd209d38ba4943494c249a8126005170c7621edd
  - kind: registry
    name: khronos_api
    version: 3.1.0
    sha: e2db585e1d738fc771bf08a151420d3ed193d9d895a36df7f6f8a9456b911ddc
  - kind: registry
    name: konst
    version: 0.4.3
    sha: f660d5f887e3562f9ab6f4a14988795b694099d66b4f5dedc02d197ba9becb1d
  - kind: registry
    name: kstring
    version: 2.0.5
    sha: 7a09b82a7f771ed02dc0dd9b27130a0fa5499fa15ed3027116c1e5e4e591bd9e
  - kind: registry
    name: kurbo
    version: 0.13.2
    sha: d81955189231c3ba88324091588384f55ff31b2b651958892675a852cc0237ed
  - kind: registry
    name: lazy_static
    version: 1.5.1
    sha: 20870f649af7073d53e38067b2a84312175d56ea15217e1b15bc83506ec50afb
  - kind: registry
    name: lebe
    version: 0.5.3
    sha: 7a79a3332a6609480d7d0c9eab957bca6b455b91bb84e66d19f5ff66294b85b8
  - kind: registry
    name: libadwaita
    version: 0.9.2
    sha: 85b9900e67182a4b5b1f157b448d94f0715c8b9770cce21cf000801917f53bfa
  - kind: registry
    name: libadwaita-sys
    version: 0.9.2
    sha: 28d3c27642b389852aa99341bd4a4c19ec6f8a2b63ebdd7f5ba1952198079ccd
  - kind: registry
    name: libc
    version: 0.2.192
    sha: 8cccbe505377e09edd634cc071be482879f2a2c6e8503a71693da34dba924308
  - kind: registry
    name: libfuzzer-sys
    version: 0.4.13
    sha: a9fd2f41a1cba099f79a0b6b6c35656cf7c03351a7bae8ff0f28f25270f929d2
  - kind: registry
    name: libgweather
    version: 4.8.0
    sha: 18dd39da07edc7e068f1b02da95d5813030343cfd94ae1f132d25695ba8e6c9f
  - kind: registry
    name: libloading
    version: 0.8.9
    sha: d7c4b02199fee7c5d21a5ae7d8cfa79a6ef5bb2fc834d6e9058e89c825efdc55
  - kind: registry
    name: libloading
    version: 0.9.1
    sha: a1832accd5a4ca2795ace4d05d15c4039be15b62d3b950eff99746a990e3cc10
  - kind: registry
    name: libm
    version: 0.2.16
    sha: b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981
  - kind: registry
    name: libredox
    version: 0.1.25
    sha: 61ff90caf6077a803a240f62fdbe88645a890bbca49ef8174c3cb0404362171d
  - kind: registry
    name: libseat
    version: 0.2.4
    sha: 6656c69b6e0366ffb83faa232f3e4fda5fc91161722d140f2c95ce2e90b1ef31
  - kind: registry
    name: libseat-sys
    version: 0.2.0
    sha: e8a484fa48be5f62a8d3ffed767779d0ab808cfead91de98ef4362d469097dfb
  - kind: registry
    name: libspa
    version: 0.10.1
    sha: 882f7427e7989dcc9d388b7f05c4630390a1d7696f9ffa469cd4a7a48f0b4c40
  - kind: registry
    name: libspa-sys
    version: 0.10.1
    sha: 3b6e17bdaf63ed0d5e4144022624032b41fd9733112e8c74ac26fc9bf1291924
  - kind: registry
    name: libudev-sys
    version: 0.1.4
    sha: 3c8469b4a23b962c1396b9b451dda50ef5b283e8dd309d69033475fa9b334324
  - kind: registry
    name: linux-raw-sys
    version: 0.12.1
    sha: 32a66949e030da00e8c7d4434b251670a91556f4144941d37452769c25d58a53
  - kind: registry
    name: linux-raw-sys
    version: 0.4.15
    sha: d26c52dbd32dccf2d10cac7725f8eae5296885fb5703b261f7d0a0739ec807ab
  - kind: registry
    name: linux-raw-sys
    version: 0.9.4
    sha: cd945864f07fe9f5371a27ad7b52a172b4b499999f1d97574c9fa68373937e12
  - kind: registry
    name: litemap
    version: 0.8.3
    sha: 47d9d19d1d6efa0109d2f65ff4c85cddd50bd572e5a00127ab10987290bcefae
  - kind: registry
    name: litrs
    version: 1.1.0
    sha: 02b614978e47ce529faee66579f2b2fe19c94aa96d910a6a9a8043b2b02d8175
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
    name: loom
    version: 0.7.3
    sha: f1611ddbf89dc6ae42cfbd51fc207836140130257646eab8d6d2fb16577db2d2
  - kind: registry
    name: loop9
    version: 0.1.5
    sha: 0fae87c125b03c1d2c0150c90365d7d6bcc53fb73a9acaef207d2d065860f062
  - kind: registry
    name: lru
    version: 0.18.5
    sha: ef9ac18847474e638e3702b76c65d4eb93428471a74778ef0f1be711717f89b5
  - kind: registry
    name: lru
    version: 0.19.2
    sha: d4e2a1b977b42ee8b53a2a4adbd1183431c493f1d1960b7ccd893e2f0b9407ba
  - kind: registry
    name: lru-slab
    version: 0.1.3
    sha: 4050469837a6ff301cd14c1f8f24f88549e6d548f24f64e2148eb0f72cebc51f
  - kind: registry
    name: mac-addr
    version: 0.3.0
    sha: d3d25b0e0b648a86960ac23b7ad4abb9717601dec6f66c165f5b037f3f03065f
  - kind: registry
    name: malloc_buf
    version: 0.0.6
    sha: 62bb907fe88d54d8d9ce32a3cceab4218ed2f6b7d35617cafe9adf84e43919cb
  - kind: registry
    name: manyhow
    version: 0.14.1
    sha: f1704b073316272a6785b70599f91f73b49022c2e290b065591ee6b9109ed8c7
  - kind: registry
    name: manyhow-macros
    version: 0.14.1
    sha: 31601db71f1f5fb6f831a18aa3052d13a62528ee4f2cba7e8c9a5e258d953725
  - kind: registry
    name: maplit
    version: 1.0.2
    sha: 3e2e65a1a2e43cfcb47a895c4c8b10d1f4a61097f9f254f183aee60cad9c651d
  - kind: registry
    name: markup5ever
    version: 0.39.0
    sha: 7122d987ec5f704ee56f6e5b41a7d93722e9aae27ae07cafa4036c4d3f9757de
  - kind: registry
    name: matchers
    version: 0.2.0
    sha: d1525a2a28c7f4fa0fc98bb91ae755d1e2d1505079e05539e35bc876b5d65ae9
  - kind: registry
    name: matrix-pickle
    version: 0.2.3
    sha: b3d65d46b7379dd0afa4a42f9b2269821d31afdee0111b5e0d74e3bee03553a0
  - kind: registry
    name: matrix-pickle-derive
    version: 0.2.3
    sha: 414b5e4c34009f2bc3fe35dd018f25755ca38858096574841c7332f99e2c7e77
  - kind: registry
    name: matrix-sdk-common
    version: 0.21.0
    sha: c115a4fed5b3942b16f54588c5d377e1cf7ab87f65e6504b962d512f30968ebb
  - kind: registry
    name: matrix-sdk-crypto
    version: 0.21.0
    sha: a15e651f32c7b4d45350eae2a6cb8c0f60100c3712f48f7b68c1934c5081e433
  - kind: registry
    name: maybe-rayon
    version: 0.1.1
    sha: 8ea1f30cedd69f0a2954655f7188c6a834246d2bcf1e315e2ac40c4b24dc9519
  - kind: registry
    name: md-5
    version: 0.11.0
    sha: 69b6441f590336821bb897fb28fc622898ccceb1d6cea3fde5ea86b090c4de98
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
    name: mime
    version: 0.3.18
    sha: d5848f5a9e8117cf94f2f90faac24a87ff81600ff8628c1e3deaab572e76bfa1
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
    name: ml-kem
    version: 0.3.8
    sha: 9925a4d0a6f32ee14147ecbc92a268e7caf4d763225c7c71241d2bae0ac61d4c
  - kind: registry
    name: module-lattice
    version: 0.2.7
    sha: c396ab437b035a3a853cb605424c527a62400ce0388cdd6391c2167b3e1e54b4
  - kind: registry
    name: moxcms
    version: 0.8.2
    sha: c43bc72de2af4ccf9054523f29f90a5d5358c7fa55b10cbed92de2208ba71191
  - kind: registry
    name: moxcms
    version: 0.9.3
    sha: 4f3bde630df94effd8757e7c27b9d9871141a5f79f1b39727c7ace2e47c5a0bf
  - kind: registry
    name: muldiv
    version: 1.0.1
    sha: 956787520e75e9bd233246045d19f42fb73242759cc57fba9611d940ae96d4b0
  - kind: registry
    name: multiversion
    version: 0.8.1
    sha: eb8a68be21d0755f83bfe47e79b896cc732687cf1903f0e50585e8d6ecc53076
  - kind: registry
    name: multiversion-macros
    version: 0.8.1
    sha: a05e0c3c3e4edaa21d87c645852ed0b0c3663752bcc6ec43353bd6189dce35e1
  - kind: registry
    name: multiversion_no_op
    version: 1.0.0
    sha: 743fb55ba31b18fb1ecef6bdc9aa2743314978ac084044301a7eee33fb99a20d
  - kind: registry
    name: n0-dns-resolver
    version: 0.1.2
    sha: bab01a5201f728edcdbd7cd33120f0e71367d34025074396b836f8a76080c33a
  - kind: registry
    name: n0-error
    version: 1.0.3
    sha: 96c2215d16de3a55894583a539e6b151fb45236c3a6da45a18a40af73dc00636
  - kind: registry
    name: n0-error-macros
    version: 1.0.3
    sha: 6217fd5f567ce1e53f324744c14fab04899861e397539c5f3cc08bd7c1dcd2de
  - kind: registry
    name: n0-future
    version: 0.3.2
    sha: e2ab99dfb861450e68853d34ae665243a88b8c493d01ba957321a1e9b2312bbe
  - kind: registry
    name: n0-watcher
    version: 1.0.1
    sha: 64bf1ecb076a87e0e3f5edcf726e7d29e788c273bb0161ba30666b53f085906c
  - kind: registry
    name: ndk
    version: 0.9.0
    sha: c3f42e7bbe13d351b6bead8286a43aac9534b82bd3cc43e47037f012ebfd62d4
  - kind: registry
    name: ndk-context
    version: 0.1.1
    sha: 27b02d87554356db9e9a873add8782d4ea6e3e58ea071a9adb9a2e8ddb884a8b
  - kind: registry
    name: ndk-sys
    version: 0.6.0+11769913
    sha: ee6cda3051665f1fb8d9e08fc35c96d5a244fb1be711a03b71118828afc9a873
  - kind: registry
    name: netdev
    version: 0.48.1
    sha: f5d2d03a8549713c9017d647eeb25c7e472c3fdb5ee35da3c2060c1b604b8ae8
  - kind: registry
    name: netlink-packet-core
    version: 0.9.0
    sha: 2d6e2daf9a8c2e21302714706860a0e6be02e03d17294ecc66b354ea7d4059dd
  - kind: registry
    name: netlink-packet-route
    version: 0.33.0
    sha: 59d48ffc8b73a506e1ff0878528c72668f2bfbc3d875b6be890a96be5d0d5576
  - kind: registry
    name: netlink-proto
    version: 0.13.0
    sha: 97e03ae6247c6cdb499e8f14e98c72b83954d85822b687056e3a21150b438f2b
  - kind: registry
    name: netlink-sys
    version: 0.9.0
    sha: c99d38e00b420df49e940fe0826e667c3dad82ac68eb4c2bbf754c1c14a83a10
  - kind: registry
    name: netwatch
    version: 0.20.3
    sha: e3e277344dc7e07c1e91ed254bf5cbc944feb2ab523caa9a7067de21ac6a0c18
  - kind: registry
    name: new_debug_unreachable
    version: 1.0.6
    sha: 650eef8c711430f1a879fdd01d4745a7deea475becfb90269c06775983bbf086
  - kind: registry
    name: nix
    version: 0.32.0
    sha: 77730ed34f01f4990cb2ea67fec715ecebc6fab9a6396cf83c5529b13f581bdc
  - kind: registry
    name: nnnoiseless
    version: 0.5.2
    sha: 805d5964d1e7a0006a7fdced7dae75084d66d18b35f1dfe81bd76929b1f8da0c
  - kind: registry
    name: no_std_io2
    version: 0.9.4
    sha: 418abd1b6d34fbf6cae440dc874771b0525a604428704c76e48b29a5e67b8003
  - kind: registry
    name: nom
    version: 7.1.3
    sha: d273983c5a657a70a3e8f2a01329822f3b8c8172b73826411a55751e404a0a4a
  - kind: registry
    name: nom
    version: 8.0.0
    sha: df9761775871bdef83bee530e60050f7e54b1105350d6884eb0fb4f46c2f9405
  - kind: registry
    name: noop_proc_macro
    version: 0.3.0
    sha: 0676bb32a98c1a483ce53e500a81ad9c3d5b3f7c920c28c24e9cb0980d0b5bc8
  - kind: registry
    name: noq
    version: 1.7.0
    sha: 89e91d0e85b20fd0d66cada5764e57c072812060005b731d4aa9513a11027753
  - kind: registry
    name: noq-proto
    version: 1.7.0
    sha: 554fa94a7dd9ef63d7b2dbf7d851466945d4ee6a0f76f512dba1f3a406d2a872
  - kind: registry
    name: noq-udp
    version: 1.7.0
    sha: 644078bb3d5ba45fcc5319a86bef2edcfbfd513affa0ac0a4d81a0d7a9079684
  - kind: registry
    name: nu-ansi-term
    version: 0.50.3
    sha: 7957b9740744892f114936ab4a57b3f487491bbeafaf8083688b16841a4240e5
  - kind: registry
    name: num
    version: 0.4.3
    sha: 35bd024e8b2ff75562e5f34e7f4905839deb4b22955ef5e73d2fea1b9813cb23
  - kind: registry
    name: num-bigint
    version: 0.4.8
    sha: c89e69e7e0f03bea5ef08013795c25018e101932225a656383bd384495ecc367
  - kind: registry
    name: num-bigint
    version: 0.5.1
    sha: 93e7820bc0a80a0238e650327316f929ba18d5be054b647490a3a6a339f3e7c0
  - kind: registry
    name: num-bigint-dig
    version: 0.9.1
    sha: a7f9a86e097b0d187ad0e65667c2f58b9254671e86e7dbb78036b16692eae099
  - kind: registry
    name: num-complex
    version: 0.4.6
    sha: 73f88a1307638156682bada9d7604135552957b7818057dcef22705b4d509495
  - kind: registry
    name: num-conv
    version: 0.2.2
    sha: 521739c6d2bac4aa25192232afe6841231376b2b26d4d9fae5ecf8ca5772e441
  - kind: registry
    name: num-derive
    version: 0.4.2
    sha: ed3955f1a9c7c0c15e092f9c887db08b1fc683305fdf6eb6684f22555355e202
  - kind: registry
    name: num-integer
    version: 0.1.47
    sha: 7ce2d95d4b3734dc35aa2f45e1aa22cd416814592a4f9d9205e11affd5b8e10b
  - kind: registry
    name: num-iter
    version: 0.1.46
    sha: c92800bd69a1eac91786bcfe9da64a897eb72911b8dc3095decbd07429e8048b
  - kind: registry
    name: num-rational
    version: 0.4.2
    sha: f83d14da390562dca69fc84082e73e548e1ad308d24accdedd2720017cb37824
  - kind: registry
    name: num-traits
    version: 0.2.19
    sha: 071dfc062690e90b734c0b2273ce72ad0ffa95f0c74596bc250dcfd960262841
  - kind: registry
    name: num_enum
    version: 0.7.6
    sha: 5d0bca838442ec211fa11de3a8b0e0e8f3a4522575b5c4c06ed722e005036f26
  - kind: registry
    name: num_enum_derive
    version: 0.7.6
    sha: 680998035259dcfcafe653688bf2aa6d3e2dc05e98be6ab46afb089dc84f1df8
  - kind: registry
    name: objc
    version: 0.2.7
    sha: 915b1b472bc21c53464d6c8461c9d3af805ba1ef837e1cac254428f4a77177b1
  - kind: registry
    name: objc-foundation
    version: 0.1.1
    sha: 1add1b659e36c9607c7aab864a76c7a4c2760cd0cd2e120f3fb8b952c7e22bf9
  - kind: registry
    name: objc-sys
    version: 0.3.5
    sha: cdb91bdd390c7ce1a8607f35f3ca7151b65afc0ff5ff3b34fa350f7d7c7e4310
  - kind: registry
    name: objc2
    version: 0.5.3
    sha: 19d5490aaf8f1d7cf7688dfa9b0ce07900e168852c45cd2c03f534dfd27cfd0b
  - kind: registry
    name: objc2
    version: 0.6.5
    sha: 08849bbd4767dfae9457696856ae1c84fe4e0281bbe4a7abff2d0e06fb7981f8
  - kind: registry
    name: objc2-app-kit
    version: 0.2.2
    sha: e4e89ad9e3d7d297152b17d39ed92cd50ca8063a89a9fa569046d41568891eff
  - kind: registry
    name: objc2-cloud-kit
    version: 0.2.2
    sha: 74dd3b56391c7a0596a295029734d3c1c5e7e510a4cb30245f8221ccea96b009
  - kind: registry
    name: objc2-contacts
    version: 0.2.2
    sha: a5ff520e9c33812fd374d8deecef01d4a840e7b41862d849513de77e44aa4889
  - kind: registry
    name: objc2-core-data
    version: 0.2.2
    sha: 617fbf49e071c178c0b24c080767db52958f716d9eabdf0890523aeae54773ef
  - kind: registry
    name: objc2-core-foundation
    version: 0.3.2
    sha: 2a180dd8642fa45cdb7dd721cd4c11b1cadd4929ce112ebd8b9f5803cc79d536
  - kind: registry
    name: objc2-core-image
    version: 0.2.2
    sha: 55260963a527c99f1819c4f8e3b47fe04f9650694ef348ffd2227e8196d34c80
  - kind: registry
    name: objc2-core-location
    version: 0.2.2
    sha: 000cfee34e683244f284252ee206a27953279d370e309649dc3ee317b37e5781
  - kind: registry
    name: objc2-encode
    version: 4.1.0
    sha: ef25abbcd74fb2609453eb695bd2f860d389e457f67dc17cafc8b8cbc89d0c33
  - kind: registry
    name: objc2-foundation
    version: 0.2.2
    sha: 0ee638a5da3799329310ad4cfa62fbf045d5f56e3ef5ba4149e7452dcf89d5a8
  - kind: registry
    name: objc2-link-presentation
    version: 0.2.2
    sha: a1a1ae721c5e35be65f01a03b6d2ac13a54cb4fa70d8a5da293d7b0020261398
  - kind: registry
    name: objc2-metal
    version: 0.2.2
    sha: dd0cba1276f6023976a406a14ffa85e1fdd19df6b0f737b063b95f6c8c7aadd6
  - kind: registry
    name: objc2-quartz-core
    version: 0.2.2
    sha: e42bee7bff906b14b167da2bac5efe6b6a07e6f7c0a21a7308d40c960242dc7a
  - kind: registry
    name: objc2-security
    version: 0.3.2
    sha: 709fe137109bd1e8b5a99390f77a7d8b2961dafc1a1c5db8f2e60329ad6d895a
  - kind: registry
    name: objc2-symbols
    version: 0.2.2
    sha: 0a684efe3dec1b305badae1a28f6555f6ddd3bb2c2267896782858d5a78404dc
  - kind: registry
    name: objc2-system-configuration
    version: 0.3.2
    sha: 7216bd11cbda54ccabcab84d523dc93b858ec75ecfb3a7d89513fa22464da396
  - kind: registry
    name: objc2-ui-kit
    version: 0.2.2
    sha: b8bb46798b20cd6b91cbd113524c490f1686f4c4e8f49502431415f3512e2b6f
  - kind: registry
    name: objc2-uniform-type-identifiers
    version: 0.2.2
    sha: 44fa5f9748dbfe1ca6c0b79ad20725a11eca7c2218bceb4b005cb1be26273bfe
  - kind: registry
    name: objc2-user-notifications
    version: 0.2.2
    sha: 76cfcbf642358e8689af64cee815d139339f3ed8ad05103ed5eaf73db8d84cb3
  - kind: registry
    name: objc_id
    version: 0.1.1
    sha: c92d4ddb4bd7b50d730c215ff871754d0da6b2178849f8a2a2ab69712d0c073b
  - kind: registry
    name: oid-registry
    version: 0.8.1
    sha: 12f40cff3dde1b6087cc5d5f5d4d65712f34016a03ed60e9c08dcc392736b5b7
  - kind: registry
    name: once_cell
    version: 1.21.4
    sha: 9f7c3e4beb33f85d45ae3e3a1792185706c8e16d043238c593331cc7cd313b50
  - kind: registry
    name: once_cell_polyfill
    version: 1.70.2
    sha: 384b8ab6d37215f3c5301a95a4accb5d64aa607f1fcb26a11b5303878451b4fe
  - kind: registry
    name: oo7
    version: 0.7.3
    sha: 3ec8290d90d67eebc9b4cbd26536f222c52a4ef99c449ee4d462057e70af2fc8
  - kind: registry
    name: openssl-probe
    version: 0.2.2
    sha: 7e036b411754132fd6b74e94b74e9a13c5cf606fa93d1885c35860d3060820b1
  - kind: registry
    name: option-operations
    version: 0.6.1
    sha: aca39cf52b03268400c16eeb9b56382ea3c3353409309b63f5c8f0b1faf42754
  - kind: registry
    name: orbclient
    version: 0.3.55
    sha: 5df339f526ea9a60e371768d50efc2f2508c7203290731565d1f7a6f71d21747
  - kind: registry
    name: ordered-stream
    version: 0.2.1
    sha: 7e27344bab6bd370563c941d3bc338c1af8c6b93245abbe4a9a75f7c03a8c41f
  - kind: registry
    name: p2panda-core
    version: 0.8.3
    sha: 7d9a15deeb017770250feb91d7b93dfc0ca62d30535c25246defb404b1232816
  - kind: registry
    name: pakery-core
    version: 0.6.2
    sha: eb44dd31ee1e4efba330cb49a1867812ab6cce7c5d650c12238b610b8750c7a4
  - kind: registry
    name: pakery-cpace
    version: 0.6.2
    sha: ff378caff4b8807caf358fc60904b6e7f868b8cfb0fafeb0a0fb6dc9e13f3cee
  - kind: registry
    name: pakery-crypto
    version: 0.6.2
    sha: 48f27010d725662c3ebc16678db85739b67590f7b847b3fe75ee0e9805100a47
  - kind: registry
    name: pango
    version: 0.22.9
    sha: 0b2022dbbd82e1c42bd950a6f1df9b98c796e725dce5ec275e03cbf9772e4efa
  - kind: registry
    name: pango-sys
    version: 0.22.11
    sha: dd6be7bdb6cde4c49703315c1818a14382ce500dce57179a8d05f1c5efe4955f
  - kind: registry
    name: papaya
    version: 0.2.5
    sha: da2442474a9404698c42509b8967f437249dbc7b50493e83020333d3943ec0ae
  - kind: registry
    name: parking
    version: 2.2.1
    sha: f38d5652c16fde515bb1ecef450ab0f6a219d619a7274976324d5e377f7dceba
  - kind: registry
    name: parking_lot
    version: 0.12.5
    sha: 93857453250e3077bd71ff98b6a65ea6621a19bb0f559a85248955ac12c45a1a
  - kind: registry
    name: parking_lot_core
    version: 0.9.12
    sha: 2621685985a2ebf1c516881c026032ac7deafcda1a2c9b7850dc81e3dfcb64c1
  - kind: registry
    name: paste
    version: 1.0.15
    sha: 57c0d7b74b563b49d38dae00a0c37d4d6de9b432382b2892f0574ddcae73fd0a
  - kind: registry
    name: pastey
    version: 0.1.1
    sha: 35fb2e5f958ec131621fdd531e9fc186ed768cbe395337403ae56c17a74c68ec
  - kind: registry
    name: pastey
    version: 0.2.4
    sha: 7a28d003a040eac4d70a6c40185593e79451f27a6e870dcdfb90b53fa7b2083b
  - kind: registry
    name: pbkdf2
    version: 0.13.0
    sha: 112d82ceb8c5bf524d9af484d4e4970c9fd5a0cc15ba14ad93dccd28873b0629
  - kind: registry
    name: pem
    version: 4.0.1
    sha: 2562f7914a879222f3cd7641f89ed8f7f0d9784cd17252fb6ca092e7eab03560
  - kind: registry
    name: pem-rfc7468
    version: 1.0.0
    sha: a6305423e0e7738146434843d1694d621cce767262b2a86910beab705e4493d9
  - kind: registry
    name: percent-encoding
    version: 2.3.2
    sha: 9b4f627cb1b25917193a259e49bdad08f671f8d9708acfd5fe0a8c1455d87220
  - kind: registry
    name: pharos
    version: 0.5.3
    sha: e9567389417feee6ce15dd6527a8a1ecac205ef62c2932bcf3d9f6fc5b78b414
  - kind: registry
    name: phf
    version: 0.13.1
    sha: c1562dc717473dbaa4c1f85a36410e03c047b2e7df7f45ee938fbef64ae7fadf
  - kind: registry
    name: phf_codegen
    version: 0.13.1
    sha: 49aa7f9d80421bca176ca8dbfebe668cc7a2684708594ec9f3c0db0805d5d6e1
  - kind: registry
    name: phf_generator
    version: 0.13.1
    sha: 135ace3a761e564ec88c03a77317a7c6b80bb7f7135ef2544dbe054243b89737
  - kind: registry
    name: phf_shared
    version: 0.13.1
    sha: e57fef6bc5981e38c2ce2d63bfa546861309f875b8a75f092d1d54ae2d64f266
  - kind: registry
    name: pico-args
    version: 0.5.0
    sha: 5be167a7af36ee22fe3115051bc51f6e6c7054c9348e28deb4f49bd6f705a315
  - kind: registry
    name: pin-project
    version: 1.2.0
    sha: a6c2123f4708bbd422630a6dae7c03f678b1ce1f1c99e4c4b3beac69c8174cc9
  - kind: registry
    name: pin-project-internal
    version: 1.2.0
    sha: 358938fd6df944c1e44bb328b60fb275f13c804aac47ba26a1165d45a3f87756
  - kind: registry
    name: pin-project-lite
    version: 0.2.19
    sha: f120c8d5021b34abd2f2ffd7ee96687cbcd6c54a3e68d86b6169f4a5cd480ffe
  - kind: registry
    name: piper
    version: 0.2.5
    sha: c835479a4443ded371d6c535cbfd8d31ad92c5d23ae9770a61bc155e4992a3c1
  - kind: registry
    name: pipewire
    version: 0.10.1
    sha: bde71084c4e25959d68f1ea54daa75e5ecdb338e5caf0b5510143b79baa32d5c
  - kind: registry
    name: pipewire-sys
    version: 0.10.1
    sha: 9ce653f53e63e5b93853218092ee9a8906a5d082c92f3f1db26316955dd63ce0
  - kind: registry
    name: pkcs8
    version: 0.10.2
    sha: f950b2377845cebe5cf8b5165cb3cc1a5e0fa5cfa3e1f7f55707d8fd82e0a7b7
  - kind: registry
    name: pkcs8
    version: 0.11.0
    sha: 451913da69c775a56034ea8d9003d27ee8948e12443eae7c038ba100a4f21cb7
  - kind: registry
    name: pkg-config
    version: 0.3.34
    sha: f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548
  - kind: registry
    name: plain
    version: 0.2.3
    sha: b4596b6d070b27117e987119b4dac604f3c58cfb0b191112e24771b2faeac1a6
  - kind: registry
    name: plist
    version: 1.11.0
    sha: 24b7d8d5181a0c291c2d97c98490da4bc3bd8968c4826523d80f6f5b04e60a0e
  - kind: registry
    name: png
    version: 0.18.1
    sha: 60769b8b31b2a9f263dae2776c37b1b28ae246943cf719eb6946a1db05128a61
  - kind: registry
    name: polling
    version: 3.12.0
    sha: 7ef68681b8567f8908e84dbaf3e0ca8d6200671d9c4b6b791b6ced20341465bb
  - kind: registry
    name: poly1305
    version: 0.9.1
    sha: 6e2d0073b297041425c7c3df6eb4792d598a15323fe63346852b092eca02904c
  - kind: registry
    name: polycool
    version: 0.4.0
    sha: 50596ddc09eb5ad5f75cacd40209568e66df71baf86e1499a0e99c4cff12a5a6
  - kind: registry
    name: polyval
    version: 0.7.3
    sha: f0fa31d631f2b2cb2a544d0aa321ce847a94764d701ca2becc411138b93d49cd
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
    name: postcard-derive
    version: 0.2.3
    sha: 81eb7aa11a5014b132321e6abc20e2e39fb32ee149890042019f08ecfb0e17ef
  - kind: registry
    name: potential_utf
    version: 0.1.6
    sha: d83eb9bc6d8e5cf568e7a1101d60ee05e81ed50ea106026f3d18deeb046d7661
  - kind: registry
    name: powerfmt
    version: 0.2.1
    sha: 4a6394b9e965e73d0a289ee54f589087e2c676aedf60885baf52c76b771e4958
  - kind: registry
    name: ppv-lite86
    version: 0.2.21
    sha: 85eae3c4ed2f50dcfe72643da4befc30deadb458a9b590d720cde2f2b1e97da9
  - kind: registry
    name: precomputed-hash
    version: 0.1.1
    sha: 925383efa346730478fb4838dbe9137d2a47675ad789c546d150a6e1dd4ab31c
  - kind: registry
    name: primal-check
    version: 0.3.4
    sha: dc0d895b311e3af9902528fbb8f928688abbd95872819320517cc24ca6b2bd08
  - kind: registry
    name: proc-macro-crate
    version: 3.5.0
    sha: e67ba7e9b2b56446f1d419b1d807906278ffa1a658a8a5d8a39dcb1f5a78614f
  - kind: registry
    name: proc-macro-utils
    version: 0.10.0
    sha: eeaf08a13de400bc215877b5bdc088f241b12eb42f0a548d3390dc1c56bb7071
  - kind: registry
    name: proc-macro2
    version: 1.0.113
    sha: 00f528c9ee4b908f08eb962dc889d0131b4f10de6eecd9e83c18fbaee1bef229
  - kind: registry
    name: profiling
    version: 1.0.18
    sha: 3d595e54a326bc53c1c197b32d295e14b169e3cfeaa8dc82b529f947fba6bcf5
  - kind: registry
    name: profiling-procmacros
    version: 1.0.18
    sha: 4488a4a36b9a4ba6b9334a32a39971f77c1436ec82c38707bce707699cc3bbcb
  - kind: registry
    name: prost
    version: 0.14.6
    sha: 3ef0b569d1d907ab3a28596aee62cf1f61dacb0529a4bedcd8e7460e2d5228b4
  - kind: registry
    name: prost-derive
    version: 0.14.6
    sha: 1ad9c5423459fa2f729b8d9235fab810aa29628b171467744fc86d21460ad70d
  - kind: registry
    name: pxfm
    version: 0.2.4
    sha: 26c301690eb006f320690710c034b16ae9951e083276b5c0adc6dce26be3d1ae
  - kind: registry
    name: qoi
    version: 0.4.1
    sha: 7f6d64c71eb498fe9eae14ce4ec935c555749aef511cca85b5568910d6e48001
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
    name: quick-xml
    version: 0.42.0
    sha: 41b1177fdf999d2321d3fb46ff47159d9c1fb9ad66a4879f8c50a0b504615e9b
  - kind: registry
    name: quote
    version: 1.0.47
    sha: 1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001
  - kind: registry
    name: r-efi
    version: 5.3.0
    sha: 69cdb34c158ceb288df11e18b4bd39de994f6657d83847bdffdbd7f346754b0f
  - kind: registry
    name: r-efi
    version: 7.2.0
    sha: 985ede7b27e96936c369ba18787c9178af0ef38d130792fc88e936242a7071c4
  - kind: registry
    name: rand
    version: 0.10.5
    sha: c3c39e495a89562f371647a166266ac5e2e5e1734a9961edbf41222eab2697d7
  - kind: registry
    name: rand
    version: 0.8.8
    sha: e058c7de0b26af77780c769414d6257830bb240f3c38477dbc2c16e5f54d6d4c
  - kind: registry
    name: rand
    version: 0.9.5
    sha: b9ef1d0d795eb7d84685bca4f72f3649f064e6641543d3a8c415898726a57b41
  - kind: registry
    name: rand_chacha
    version: 0.3.1
    sha: e6c10a63a0fa32252be49d21e7709d4d4baf8d231c2dbce1eaa8141b9b127d88
  - kind: registry
    name: rand_chacha
    version: 0.9.0
    sha: d3022b5f1df60f26e1ffddd6c66e8aa15de382ae63b3a0c1bfc0e4d3e3f325cb
  - kind: registry
    name: rand_core
    version: 0.10.1
    sha: 63b8176103e19a2643978565ca18b50549f6101881c443590420e4dc998a3c69
  - kind: registry
    name: rand_core
    version: 0.6.4
    sha: ec0be4795e2f6a28069bec0b5ff3e2ac9bafc99e6a9a7dc3547996c5c816922c
  - kind: registry
    name: rand_core
    version: 0.9.5
    sha: 76afc826de14238e6e8c374ddcc1fa19e374fd8dd986b0d2af0d02377261d83c
  - kind: registry
    name: rand_pcg
    version: 0.10.3
    sha: eb95882a1e14462c69aea9984bb261293ccfe6022ef8de0eda18bd5afb0052df
  - kind: registry
    name: rand_xoshiro
    version: 0.7.0
    sha: f703f4665700daf5512dcca5f43afa6af89f09db47fb56be587f80636bda2d41
  - kind: registry
    name: rav1e
    version: 0.8.1
    sha: 43b6dd56e85d9483277cde964fd1bdb0428de4fec5ebba7540995639a21cb32b
  - kind: registry
    name: ravif
    version: 0.13.0
    sha: e52310197d971b0f5be7fe6b57530dcd27beb35c1b013f29d66c1ad73fbbcc45
  - kind: registry
    name: raw-window-handle
    version: 0.6.2
    sha: 20675572f6f24e9e76ef639bc5552774ed45f1c30e2951e1e99c59888861c539
  - kind: registry
    name: rayon
    version: 1.12.0
    sha: fb39b166781f92d482534ef4b4b1b2568f42613b53e5b6c160e24cfbfa30926d
  - kind: registry
    name: rayon-core
    version: 1.13.0
    sha: 22e18b0f0062d30d4230b2e85ff77fdfe4326feb054b9783a3460d8435c8ab91
  - kind: registry
    name: rcgen
    version: 0.14.12
    sha: 583c44c2a24fa99b42f798a62fb22a13ec819d1d381d58a424453ebfda8e724e
  - kind: registry
    name: readlock
    version: 0.1.11
    sha: 6da6f291b23556edd9edaf655a0be2ad8ef8002ff5f1bca62b264f3f58b53f34
  - kind: registry
    name: realfft
    version: 3.5.1
    sha: 538895ccf2006b473aafbe8d72770e21038961ab67aae34f3c577485fc703a7d
  - kind: registry
    name: redox_syscall
    version: 0.4.1
    sha: 4722d768eff46b75989dd134e5c353f0d6296e5aaa3132e776cbdb56be7731aa
  - kind: registry
    name: redox_syscall
    version: 0.5.18
    sha: ed2bf2547551a7053d6fdfafda3f938979645c44812fbfcda098faae3f1a362d
  - kind: registry
    name: redox_syscall
    version: 0.9.5
    sha: 580c875845b41ecb1564ad1ae4703044cef774145e3d7a94dc2b3fa7c97868fd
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
    name: reloadable-core
    version: 0.1.0
    sha: 1dc20ac1418988b60072d783c9f68e28a173fb63493c127952f6face3b40c6e0
  - kind: registry
    name: reloadable-state
    version: 0.1.0
    sha: 3853ef78d45b50f8b989896304a85239539d39b7f866a000e8846b9b72d74ce8
  - kind: registry
    name: reqwest
    version: 0.13.5
    sha: 16a1cfa75cc186dd73d5818e510e042e40927bccc9c236b061cea97e1eb08029
  - kind: registry
    name: resvg
    version: 0.51.0
    sha: 30b1d5d388d99fc4d575e4bb7c649638990e4468b1f4ac17ac6a92f974f96851
  - kind: registry
    name: rgb
    version: 0.8.53
    sha: 47b34b781b31e5d73e9fbc8689c70551fd1ade9a19e3e28cfec8580a79290cc4
  - kind: registry
    name: ring
    version: 0.17.14
    sha: a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7
  - kind: registry
    name: rmp
    version: 0.8.15
    sha: 4ba8be72d372b2c9b35542551678538b562e7cf86c3315773cae48dfbfe7790c
  - kind: registry
    name: rmp-serde
    version: 1.3.1
    sha: 72f81bee8c8ef9b577d1681a70ebbc962c232461e397b22c208c43c04b67a155
  - kind: registry
    name: roxmltree
    version: 0.21.3
    sha: 4a9cd7b33b8883867a277a43930e18c9ba8a6e0c4950fddc95e4bab50609787a
  - kind: registry
    name: ruma
    version: 0.18.0
    sha: 7b23460f628d871a98817fb3464137a0ca4fe3ca0eb4c208af763e8197ceb46b
  - kind: registry
    name: ruma-client-api
    version: 0.26.0
    sha: 2b5683c0721fbb60a312a3800750a5fcd771989ae114a1c7db9057d5aa5520b0
  - kind: registry
    name: ruma-common
    version: 0.21.0
    sha: 74abf470717970204715ca459e6262bfa2914661742a1b76666d393c302a67b7
  - kind: registry
    name: ruma-events
    version: 0.36.0
    sha: 1d67250468a5e7395ec8f24ab0f7e582ac1c7405272a6c0bbdc387f7172684e9
  - kind: registry
    name: ruma-federation-api
    version: 0.17.0
    sha: e9d8d98d10fdecbfc006d67c38b1e5f7c4568f6ffb151298227543353532a459
  - kind: registry
    name: ruma-html
    version: 0.10.0
    sha: 7f430da060178156ce1ef19cb77d7144a3d120455607696343fa24449a2f3d7b
  - kind: registry
    name: ruma-identifiers-validation
    version: 0.14.1
    sha: 298498dd2676dc94ffb81649531a37984ec21788cb1735c2ea9c85cbfa462247
  - kind: registry
    name: ruma-macros
    version: 0.20.3
    sha: a4625d3bef3388bc04377ba9fa2fcb81d12ddc001047b5f2f52be7aa58651e15
  - kind: registry
    name: ruma-signatures
    version: 0.23.0
    sha: dbacddc59e931d0349bdee7de3d4eb26135b83461b03e21df27994d6f421682c
  - kind: registry
    name: rustc-hash
    version: 2.1.5
    sha: 2af34bff64b5830c0d8e220b4e63492bc310b6abc7a97cd7dd4e28899b98ffbf
  - kind: registry
    name: rustc_version
    version: 0.4.1
    sha: cfcb3a22ef46e85b45de6ee7e79d063319ebb6594faafcf1c225ea92ab6e9b92
  - kind: registry
    name: rustfft
    version: 6.4.1
    sha: 21db5f9893e91f41798c88680037dba611ca6674703c1a18601b01a72c8adb89
  - kind: registry
    name: rusticata-macros
    version: 4.1.0
    sha: faf0c4a6ece9950b9abdb62b1cfcf2a68b3b67a10ba445b3bb85be2a293d0632
  - kind: registry
    name: rustix
    version: 0.38.44
    sha: fdb5bc1ae2baa591800df16c9ca78619bf65c0488b41b96ccec5d11220d8c154
  - kind: registry
    name: rustix
    version: 1.1.7
    sha: 78fc28619c8989d5a51b5e9d2aa50debdfbb0ede0659b117f31a1bf800072f51
  - kind: registry
    name: rustls
    version: 0.23.49
    sha: 4f50569e424c72a5b49c9f321ca3ecde65f8eb362d4e4c97d651575eb6bec11f
  - kind: registry
    name: rustls-cert-file-reader
    version: 0.4.2
    sha: 8bb47c2a50fdfdaf95b0ac8b12620fc327da1fd4adbb30d0c56d866b005873ff
  - kind: registry
    name: rustls-cert-read
    version: 0.3.0
    sha: dd46e8c5ae4de3345c4786a83f99ec7aff287209b9e26fa883c473aeb28f19d5
  - kind: registry
    name: rustls-cert-reloadable-resolver
    version: 0.7.1
    sha: fe1baa8a3a1f05eaa9fc55aed4342867f70e5c170ea3bfed1b38c51a4857c0c8
  - kind: registry
    name: rustls-native-certs
    version: 0.8.5
    sha: 4a073f5dc7469f984c52ad2752b63b0807745133b6de880b7b64c1ac4c48aec4
  - kind: registry
    name: rustls-pki-types
    version: 1.16.0
    sha: 102f35f7de7b06d8c61f1cff6592f5253e0dea431c74867aad5dfd70f44663fb
  - kind: registry
    name: rustls-platform-verifier
    version: 0.7.1
    sha: 1167586491e2b18b8bfbb293e8180ec17c201c4f076d7cb3070ca964e7598f98
  - kind: registry
    name: rustls-platform-verifier-android
    version: 0.2.0
    sha: eec689c0bc40ff2458a5977b6619cb718087084a18e02a131c599b62d05e1a5f
  - kind: registry
    name: rustls-webpki
    version: 0.103.17
    sha: e3a0760a887c14823fca5a1c970b01d47c328c696c0c64829d1df50e8f853fd5
  - kind: registry
    name: rustversion
    version: 1.0.23
    sha: cf54715a573b99ac80df0bc206da022bcd442c974952c7b9720069370852e21f
  - kind: registry
    name: ryu
    version: 1.0.23
    sha: 9774ba4a74de5f7b1c1451ed6cd5285a32eddb5cccb8cc655a4e50009e06477f
  - kind: registry
    name: safe_arch
    version: 0.7.4
    sha: 96b02de82ddbe1b636e6170c21be622223aea188ef2e139be0a5b219ec215323
  - kind: registry
    name: same-file
    version: 1.0.6
    sha: 93fc1dc3aaa9bfed95e02e6eadabb4baf7e3078b0bd1b4d7b6b0b68378900502
  - kind: registry
    name: schannel
    version: 0.1.31
    sha: 9d6a5ee0111f29595ffb95fc780133e0761a4482075b081b45b35a75aa526078
  - kind: registry
    name: scoped-tls
    version: 1.0.1
    sha: e1cf6437eb19a8f4a6cc0f7dca544973b0b78843adbfeb3683d1a94a0024a294
  - kind: registry
    name: scopeguard
    version: 1.2.0
    sha: 94143f37725109f92c262ed2cf5e59bce7498c01bcc1502d7b9afe439a4e9f49
  - kind: registry
    name: security-framework
    version: 3.7.0
    sha: b7f4bc775c73d9a02cde8bf7b2ec4c9d12743edf609006c7facc23998404cd1d
  - kind: registry
    name: security-framework-sys
    version: 2.17.0
    sha: 6ce2691df843ecc5d231c0b14ece2acc3efb62c0a398c7e1d875f3983ce020e3
  - kind: registry
    name: seize
    version: 0.5.1
    sha: 5b55fb86dfd3a2f5f76ea78310a88f96c4ea21a3031f8d212443d56123fd0521
  - kind: registry
    name: semver
    version: 1.0.28
    sha: 8a7852d02fc848982e0c167ef163aaff9cd91dc640ba85e263cb1ce46fae51cd
  - kind: registry
    name: send_wrapper
    version: 0.6.0
    sha: cd0b0ec5f1c1ca621c432a25813d8d60c88abe6d3e08a3eb9cf37d97a0fe3d73
  - kind: registry
    name: serde
    version: 1.0.230
    sha: 8437a8b4601ee770ce0c773480d21c760ee62f8fd64acfa662c4ab70a984f7a9
  - kind: registry
    name: serde_bytes
    version: 0.11.19
    sha: a5d440709e79d88e51ac01c4b72fc6cb7314017bb7da9eeff678aa94c10e3ea8
  - kind: registry
    name: serde_core
    version: 1.0.230
    sha: 10d1b8f4d9b0d838d1d99669695e4f1624eee663c864b8082bf19e9ee97d9d28
  - kind: registry
    name: serde_derive
    version: 1.0.230
    sha: b0ae7ca74a3d1f19b1f0505dd53c9be96d8f4b54175516764124da7422cfb85e
  - kind: registry
    name: serde_html_form
    version: 0.4.2
    sha: 5cb47bbdfe5aaf62921705c1be39c4bde7da0ac74cb3d64f3038869c7097ae2f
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
    name: serdect
    version: 0.4.3
    sha: 66cf8fedced2fcf12406bcb34223dffb92eaf34908ede12fed414c82b7f00b3e
  - kind: registry
    name: sha1
    version: 0.11.0
    sha: aacc4cc499359472b4abe1bf11d0b12e688af9a805fa5e3016f9a386dc2d0214
  - kind: registry
    name: sha1_smol
    version: 1.0.1
    sha: bbfa15b3dddfee50a0fff136974b3e1bde555604ba463834a7eb7deb6417705d
  - kind: registry
    name: sha2
    version: 0.10.9
    sha: a7507d819769d01a365ab707794a4084392c824f54a7a6a7862f8c3d0892b283
  - kind: registry
    name: sha2
    version: 0.11.3
    sha: 820083d430c52864bf834423fc988cbcf61685d6f9d22a765a64e3f6cfe3521c
  - kind: registry
    name: sha3
    version: 0.12.0
    sha: bc9bad02c26382724b2d2692c6f179285e4b54eeecd7968f52a50059c3c11759
  - kind: registry
    name: shake
    version: 0.1.0
    sha: 09057cb2149ad4cbd2da1e26b351f9a4c354219421229c69c3063e6f61947c4a
  - kind: registry
    name: sharded-slab
    version: 0.1.7
    sha: f40ca3c46823713e0d4209592e8d6e826aa57e928f09752619fc696c499637f6
  - kind: registry
    name: shlex
    version: 1.3.0
    sha: 0fda2ff0d084019ba4d7c6f371c95d8fd75ce3524c3cb8fb653a3023f6323e64
  - kind: registry
    name: shlex
    version: 2.0.1
    sha: f8fadd59c855ef2080decdef8ff161eb6661b86933c9d82e5ba29dc602a55aba
  - kind: registry
    name: signal-hook
    version: 0.4.7
    sha: e172ce136889b21a5488cfe8601c0a2c97cff11816705e9ab91943b4778efb07
  - kind: registry
    name: signal-hook-registry
    version: 1.4.9
    sha: e8688983a5d291cd2220e0f2823aa7b29a2c221ae7066b5815408ea3a3808a34
  - kind: registry
    name: signature
    version: 2.2.0
    sha: 77549399552de45a898a580c1b41d445bf730df867cc44e6c0233bbc4b8329de
  - kind: registry
    name: signature
    version: 3.0.0
    sha: 28d567dcbaf0049cb8ac2608a76cd95ff9e4412e1899d389ee400918ca7537f5
  - kind: registry
    name: simd-adler32
    version: 0.3.10
    sha: 3a219298ac11a56ea9a6d2120044824d6f01aeb034955e7af7bc16858527deea
  - kind: registry
    name: simd_cesu8
    version: 1.2.1
    sha: 51d61a816cde498a2e06c57cadc42c3f2f149eadcaf9e18ab388d4190d683873
  - kind: registry
    name: simd_helpers
    version: 0.1.1
    sha: f48ea32978b7ad365bd1ecce83827746d5d50dc006a8c85112b7acc3c716e3e7
  - kind: registry
    name: simdutf8
    version: 0.1.5
    sha: e3a9fe34e3e7a50316060351f37187a3f546bce95496156754b601a5fa71b76e
  - kind: registry
    name: simple-dns
    version: 0.13.1
    sha: 8aea2b78df6bbe38fb98d2c8140ada65fb63a314246a0c38626140dd21c69ff7
  - kind: registry
    name: simplecss
    version: 0.2.2
    sha: 7a9c6883ca9c3c7c90e888de77b7a5c849c779d25d74a1269b0218b14e8b136c
  - kind: registry
    name: siphasher
    version: 1.0.6
    sha: cec46f711611ccc34f2e73b2c8a1ae785dc993c84467a374c7f9f70cc30acfb5
  - kind: registry
    name: sirocco
    version: 0.4.3
    sha: fe0bb60b4d32f2b470fe03345e9595395ea33f6ae1e41d2b2d83a8d7efe03fab
  - kind: registry
    name: slab
    version: 0.4.12
    sha: 0c790de23124f9ab44544d7ac05d60440adc586479ce501c1d6d7da3cd8c9cf5
  - kind: registry
    name: slotmap
    version: 1.1.1
    sha: bdd58c3c93c3d278ca835519292445cb4b0d4dc59ccfdf7ceadaab3f8aeb4038
  - kind: registry
    name: smallvec
    version: 1.16.7
    sha: a45c9b37f353e2af7d6d19bee9af91fb0c46dec0cdf92fa014e882ee916cb56b
  - kind: registry
    name: smithay-client-toolkit
    version: 0.19.2
    sha: 3457dea1f0eb631b4034d61d4d8c32074caa6cd1ab2d59f2327bd8461e2c0016
  - kind: registry
    name: smol_str
    version: 0.1.24
    sha: fad6c857cbab2627dcf01ec85a623ca4e7dcb5691cbaa3d7fb7653671f0d09c9
  - kind: registry
    name: smol_str
    version: 0.2.2
    sha: dd538fb6910ac1099850255cf94a94df6551fbdd602454387d0adb2d1ca6dead
  - kind: registry
    name: socket2
    version: 0.6.7
    sha: 6c82ecb6d3ec0fdcb95f7888314ae961077031c05fb6977ed0f27dab5433f17b
  - kind: registry
    name: spez
    version: 0.1.2
    sha: c87e960f4dca2788eeb86bbdde8dd246be8948790b7618d656e68f9b720a86e8
  - kind: registry
    name: spin
    version: 0.10.1
    sha: 023a211cb3138dbc438680b32560ad89f699977624c9f8dbb95a47d5b4c07dd3
  - kind: registry
    name: spin
    version: 0.9.9
    sha: 3763264f6b73151db08c50ff20d7d8a0b8796e021cdea7ceedad07b80155fa0e
  - kind: registry
    name: spki
    version: 0.7.3
    sha: d91ed6c858b01f942cd56b37a94b3e0a1798290327d1236e4d9cf4eaca44d29d
  - kind: registry
    name: spki
    version: 0.8.1
    sha: 7ef958a98b9d5da290cfc78946e9f3e61e1e62a18db0d92cac0b83cc161491a9
  - kind: registry
    name: sponge-cursor
    version: 0.1.0
    sha: 3a0219bd7d979d58245a4f41f695e1ac9f8befdffadd7f61f1bae9e39abc6620
  - kind: registry
    name: stable_deref_trait
    version: 1.2.1
    sha: 6ce2be8dc25455e1f91df71bfa12ad37d7af1092ae736f3a6cd0e37bc7810596
  - kind: registry
    name: static_assertions
    version: 1.1.0
    sha: a2eb9349b6444b326872e140eb1cf5e7c522154d69e7a0ffb0fb81c06b37543f
  - kind: registry
    name: strength_reduce
    version: 0.2.4
    sha: fe895eb47f22e2ddd4dabc02bce419d2e643c8e3b585c78158b349195bc24d82
  - kind: registry
    name: strict-num
    version: 0.1.1
    sha: 6637bab7722d379c8b41ba849228d680cc12d0a45ba1fa2b48f2a30577a06731
  - kind: registry
    name: string_cache
    version: 0.9.0
    sha: a18596f8c785a729f2819c0f6a7eae6ebeebdfffbfe4214ae6b087f690e31901
  - kind: registry
    name: string_cache_codegen
    version: 0.6.1
    sha: 585635e46db231059f76c5849798146164652513eb9e8ab2685939dd90f29b69
  - kind: registry
    name: strsim
    version: 0.11.1
    sha: 7da8b5736845d9f2fcb837ea5d9e2628564b3b043a70948a3f0b778838c5fb4f
  - kind: registry
    name: strum
    version: 0.28.0
    sha: 9628de9b8791db39ceda2b119bbe13134770b56c138ec1d3af810d045c04f9bd
  - kind: registry
    name: strum_macros
    version: 0.28.0
    sha: ab85eea0270ee17587ed4156089e10b9e6880ee688791d45a905f5b1ca36f664
  - kind: registry
    name: subtle
    version: 2.6.1
    sha: 13c2bddecc57b384dee18652358fb23172facb8a2c51ccc10d74c157bdea3292
  - kind: registry
    name: svgtypes
    version: 0.16.2
    sha: 9f12b12995e3638c70618c1facb1ce65302f6a6f706b675f07c58a5d7391120e
  - kind: registry
    name: swarm-discovery
    version: 0.6.6
    sha: c349937bc28998d12eed97a4fabcf71e78e15342b10af81eb99e6e0c248ba5fd
  - kind: registry
    name: syn
    version: 2.0.119
    sha: 872831b642d1a07999a962a351ed35b955ea2cfc8f3862091e2a240a84f17297
  - kind: registry
    name: syn
    version: 3.0.11
    sha: 5a94fe7f87ab77057b1672484e386eb8645b0b9b59db4ee8caca9ee41997aef2
  - kind: registry
    name: sync_wrapper
    version: 1.0.3
    sha: 38e2e59f9899319b8392d162b49e5c1aa92bea310f46378de43eba6e47f5aebb
  - kind: registry
    name: synstructure
    version: 0.13.2
    sha: 728a70f3dbaf5bab7f0c4b1ac8d7ae5ea60a4b5549c8a5914361c99147a709d2
  - kind: registry
    name: synstructure
    version: 0.14.0
    sha: 901704edd0dfe137f1987838ee4f259e4e063c31371bdb423f7ae38ec6f77f02
  - kind: registry
    name: system-configuration
    version: 0.8.0
    sha: 501336eb7ba9e417300a6a0fa985721065467aa83a6dcf0422a8e43e4c0328fa
  - kind: registry
    name: system-configuration-sys
    version: 0.6.0
    sha: 8e1d1b10ced5ca923a1fcb8d03e96b8d3268065d724548c0211415ff6ac6bac4
  - kind: registry
    name: system-deps
    version: 7.0.8
    sha: 396a35feb67335377e0251fcbc1092fc85c484bd4e3a7a54319399da127796e7
  - kind: registry
    name: system-deps
    version: 9.0.1
    sha: db551ad38aac61d5e0343e0eeeb0163be3115c4e23b6a025959570ee0c03c67d
  - kind: registry
    name: target-features
    version: 0.1.6
    sha: c1bbb9f3c5c463a01705937a24fdabc5047929ac764b2d5b9cf681c1f5041ed5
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
    name: tendril
    version: 0.5.1
    sha: 5fed54709c5b3a53d09bb1c113ea4f5ceafd1e772ddcb0030a82e1d56c087b08
  - kind: registry
    name: thiserror
    version: 1.0.69
    sha: b6aaf5339b578ea85b50e080feb250a3e8ae8cfcdff9a461c9ec2904bc923f52
  - kind: registry
    name: thiserror
    version: 2.0.24
    sha: c21300cb2a837045128c2d4c73955e9e85128ad08d789c1b41c24ee1b116d8d6
  - kind: registry
    name: thiserror-impl
    version: 1.0.69
    sha: 4fee6c4efc90059e10f81e6d42c60a18f76588c3d74cb83a0b242a2b6c7504c1
  - kind: registry
    name: thiserror-impl
    version: 2.0.24
    sha: a34eeede7ab47a68da2c8682932c532f95f05d48040854615b1abea0beb3f2a1
  - kind: registry
    name: thread_local
    version: 1.1.10
    sha: 1ad99c4c6d32803332c548b1af0540b357b3f5fc0be8f6c6bfe8b2e6ae784070
  - kind: registry
    name: tiff
    version: 0.11.3
    sha: b63feaf3343d35b6ca4d50483f94843803b0f51634937cc2ec519fc32232bc52
  - kind: registry
    name: time
    version: 0.3.55
    sha: cdb87b95ec50ddfa440816d227a17b2ccbdda963a316a727fda0fc4334f7d134
  - kind: registry
    name: time-core
    version: 0.1.9
    sha: 9e1c906769ad99c88eaa54e728060edef082f8e358ff32030cb7c7d315e81109
  - kind: registry
    name: time-macros
    version: 0.2.32
    sha: 7e689342a48d2ea927c87ea50cabf8594854bf940e9310208848d680d668ed85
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
    name: tinyvec
    version: 1.13.3
    sha: fd3ca314f692efd6c868f8408f53fe444634a845f96c028b97d35f6a1f79f0ee
  - kind: registry
    name: tokio
    version: 1.55.1
    sha: a24fcb985fb3225094813ef0a31bf46ac93c9cae3c875f0930cf111b55c347ec
  - kind: registry
    name: tokio-macros
    version: 2.7.2
    sha: 78773a2a397f451582ce068015985c33193cf6dea8b74d2a639fe457b2f07b0e
  - kind: registry
    name: tokio-rustls
    version: 0.26.6
    sha: c9cc2678c2cdd569ef8215e2afd7954ada2ae20b4fdd2c5fe6139a3b02d105db
  - kind: registry
    name: tokio-rustls-acme
    version: 0.11.0
    sha: e2e2a210c9601ec39aded15a23beba9b2a7be8a41b6615798a20892cac3562e8
  - kind: registry
    name: tokio-stream
    version: 0.1.19
    sha: a3d06f0b082ba57c26b79407372e57cf2a1e28124f78e9479fe80322cf53420b
  - kind: registry
    name: tokio-util
    version: 0.7.20
    sha: e464cf451ba96ebfc6f9b6542f17ee8b8956e33f1e40d9690624e59d7a7f8a4b
  - kind: registry
    name: tokio-websockets
    version: 0.13.4
    sha: 9c0b2bf81da5942ea4a3754b29770ad29a37c37b87de363977814d1c8773cee8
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
    name: tower
    version: 0.5.3
    sha: ebe5ef63511595f1344e2d5cfa636d973292adc0eec1f0ad45fae9f0851ab1d4
  - kind: registry
    name: tower-http
    version: 0.6.11
    sha: 4cfcf7e2740e6fc6d4d688b4ef00650406bb94adf4731e43c096c3a19fe40840
  - kind: registry
    name: tower-layer
    version: 0.3.3
    sha: 121c2a6cda46980bb0fcd1647ffaf6cd3fc79a013de288782836f6df9c48780e
  - kind: registry
    name: tower-service
    version: 0.3.3
    sha: 8df9b6e13f2d32c91b9bd719c00d1958837bc7dec474d94952798cc8e69eeec3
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
    name: tracing-log
    version: 0.2.0
    sha: ee855f1f400bd0e5c02d150ae5de3840039a3f54b025156404e34c23c03f47c3
  - kind: registry
    name: tracing-subscriber
    version: 0.3.24
    sha: 9e98ad6ef3fc67ef03a0d0907ced80cb96de58862a9bcca4cb7b97405178c213
  - kind: registry
    name: transpose
    version: 0.2.3
    sha: 1ad61aed86bc3faea4300c7aee358b4c6d0c8d6ccc36524c96e4c92ccf26e77e
  - kind: registry
    name: try-lock
    version: 0.2.5
    sha: e421abadd41a4225275504ea4d6566923418b7f05506fbc9c0fe86ba7396114b
  - kind: registry
    name: typenum
    version: 1.20.1
    sha: b6f5e870be6c3b371b77fe0ee0bafb859fa4964b4404c27de1d380043c4dda20
  - kind: registry
    name: typewit
    version: 1.15.2
    sha: 214ca0b2191785cbc06209b9ca1861e048e39b5ba33574b3cedd58363d5bb5f6
  - kind: registry
    name: udev
    version: 0.9.3
    sha: af4e37e9ea4401fc841ff54b9ddfc9be1079b1e89434c1a6a865dd68980f7e9f
  - kind: registry
    name: uds_windows
    version: 1.2.1
    sha: f2f6fb2847f6742cd76af783a2a2c49e9375d0a111c7bef6f71cd9e738c72d6e
  - kind: registry
    name: ulid
    version: 3.0.0
    sha: 947dde63b6d514cc5e044edad4e0ca7261afd1099d16c83d942cb2b2f348689c
  - kind: registry
    name: unicase
    version: 2.10.0
    sha: 357cc3acc6a036009fd6c973ed009037c732d60d0b4f6c673e9041497482a28f
  - kind: registry
    name: unicode-ident
    version: 1.0.27
    sha: a2c754d6c33795a1c324727428e5a7dedb5b06195f9890bdbcba760d3e246563
  - kind: registry
    name: unicode-segmentation
    version: 1.14.0
    sha: 8d309bcbf7a8c8c9b320728bfe9b8c49c0f177e26fd5bff47528db4cb7df8ddc
  - kind: registry
    name: unicode-width
    version: 0.2.3
    sha: ca718471876992059f251e33aafc334346ada08042b7661dd1fe313a9bced557
  - kind: registry
    name: unicode-xid
    version: 0.2.6
    sha: ebc1c04c71510c7f702b52b7c350734c9ff1295c464a03335b00bb84fc54f853
  - kind: registry
    name: universal-hash
    version: 0.6.1
    sha: f4987bdc12753382e0bec4a65c50738ffaabc998b9cdd1f952fb5f39b0048a96
  - kind: registry
    name: untrusted
    version: 0.9.0
    sha: 8ecb6da28b8a351d773b68d5825ac39017e680750f980f3a1a85cd8dd28a47c1
  - kind: registry
    name: ureq
    version: 3.6.1
    sha: b019e091c7f0b7d69ff216293c10bfaffc2073516b55ee4bb38e897fbed17559
  - kind: registry
    name: ureq-proto
    version: 0.7.3
    sha: c52bf72dd94070b2931265ffa590a5a6db92a6878e1795ce0c5591196edb0704
  - kind: registry
    name: url
    version: 2.5.9
    sha: f00cd2407bb42c0ef17be88d4cf020f5cceffd121665bac9b8b9493a369b3b1a
  - kind: registry
    name: usvg
    version: 0.51.0
    sha: df9fda038c83cfdaa2e872e0ca3256df6e5c31961285e316e642520c66d72074
  - kind: registry
    name: utf8-zero
    version: 0.8.1
    sha: b8c0a043c9540bae7c578c88f91dda8bd82e59ae27c21baca69c8b191aaf5a6e
  - kind: registry
    name: utf8_iter
    version: 1.1.0
    sha: af3bd9d3e571c26fcce9d033b87ea5ab061b8d2ffe9b7a5675d810d68f03edf0
  - kind: registry
    name: utf8parse
    version: 0.2.2
    sha: 06abde3611657adf66d383f00b093d7faecc7fa57071cce2578660c9f1010821
  - kind: registry
    name: utf_types
    version: 1.0.0
    sha: 3a3b425286980a367278453f3b6d28cdcb134b574e5a35824a6ff5eebad50bb6
  - kind: registry
    name: uuid
    version: 1.30.0
    sha: 22fba122fa19a06b197404c06a270ca3f71336b6be37e3caacbb1f8060bd844b
  - kind: registry
    name: v_frame
    version: 0.3.9
    sha: 666b7727c8875d6ab5db9533418d7c764233ac9c0cff1d469aec8fa127597be2
  - kind: registry
    name: valuable
    version: 0.1.1
    sha: ba73ea9cf16a25df0c8caa16c51acb937d5712a8429db78a3ee29d5dcacd3a65
  - kind: registry
    name: version-compare
    version: 0.2.2
    sha: 0d4a1f349e2ec5ca1ec3dcaa1baae4dac542a45b9d7ea1778f88ab1ed96e48c9
  - kind: registry
    name: version_check
    version: 0.9.5
    sha: 0b928f33d975fc6ad9f86c8f283853ad26bdd5b10b7f1542aa2fa15e2289105a
  - kind: registry
    name: vodozemac
    version: 0.12.0
    sha: 141746cd3ef502533da3937f1cab5290e88f3c7331d195da8f222ccf5e2dc6ce
  - kind: registry
    name: walkdir
    version: 2.5.1
    sha: b42e295b7452c4604982280d8586001fcad9b8b201cac67bca9771e7a7475403
  - kind: registry
    name: want
    version: 0.3.2
    sha: ec4cdd0dd910afe868b7ef477227d8d538b46b3075031afee8a9f2acb0a2ed0b
  - kind: registry
    name: wasi
    version: 0.11.1+wasi-snapshot-preview1
    sha: ccf3ec651a847eb01de73ccad15eb7d99f80485de043efb2f370cd654f4ea44b
  - kind: registry
    name: wasip2
    version: 1.0.4+wasi-0.2.12
    sha: b67efb37e106e55ce722a510d6b5f9c17f083e5fc79afc2badeb12cc313d9487
  - kind: registry
    name: wasm-bindgen
    version: 0.2.131
    sha: 18e5f814917065b8ddd19846d13f505774b4a5467eecb0bbe8d4b09212855868
  - kind: registry
    name: wasm-bindgen-futures
    version: 0.4.81
    sha: 251b574f4957d9436b8af2536b4a26570593b4d752187881b07d9e231d5e608c
  - kind: registry
    name: wasm-bindgen-macro
    version: 0.2.131
    sha: d872aa2e0562d356030319721e531a8ed7d9a5993665fdbec34164f39b91b1a8
  - kind: registry
    name: wasm-bindgen-macro-support
    version: 0.2.131
    sha: 7ee02243e690d838d8614750216a99a50c90d06273916bfe0fc863c708b95fe1
  - kind: registry
    name: wasm-bindgen-shared
    version: 0.2.131
    sha: dade1fafdb9d96e4fe7a4797eab844745770c213fed7782d44f9315167bc87b4
  - kind: registry
    name: wasm-streams
    version: 0.5.0
    sha: 9d1ec4f6517c9e11ae630e200b2b65d193279042e28edd4a2cda233e46670bbb
  - kind: registry
    name: wayland-backend
    version: 0.3.17
    sha: 38a91b4eaddff87b1cd1074985e3713da4af2c49742d1b356b2c01670a67a078
  - kind: registry
    name: wayland-client
    version: 0.31.15
    sha: e3c36a0f861ad76d0901f2800b46321410d9f73f2ea88aac0650d86c32688073
  - kind: registry
    name: wayland-csd-frame
    version: 0.3.0
    sha: 625c5029dbd43d25e6aa9615e88b829a5cad13b2819c4ae129fdbb7c31ab4c7e
  - kind: registry
    name: wayland-cursor
    version: 0.31.14
    sha: 4a52d18780be9b1314328a3de5f930b73d2200112e3849ca6cb11822793fb34d
  - kind: registry
    name: wayland-egl
    version: 0.32.11
    sha: 9b97bdb7c49e5bd9b7562f38ff84f0dad47079fdc9e926f691a787f6dbc05451
  - kind: registry
    name: wayland-protocols
    version: 0.32.13
    sha: 23d0c813de3daa2ed6520af85a3bd49b0e722a3078506899aa9686fea58dc4b6
  - kind: registry
    name: wayland-protocols-misc
    version: 0.3.12
    sha: 6e9567599ef23e09b8dad6e429e5738d4509dfc46b3b21f32841a304d16b29c8
  - kind: registry
    name: wayland-protocols-plasma
    version: 0.3.12
    sha: 2b6d8cf1eb2c1c31ed1f5643c88a6e53538129d4af80030c8cabd1f9fa884d91
  - kind: registry
    name: wayland-protocols-wlr
    version: 0.3.12
    sha: eb04e52f7836d7c7976c78ca0250d61e33873c34156a2a1fc9474828ec268234
  - kind: registry
    name: wayland-scanner
    version: 0.31.11
    sha: 338e30461b3a2b67d70eb30a6d89f8e0c93a833e07d2ae89085cd070c4a00ac0
  - kind: registry
    name: wayland-server
    version: 0.31.14
    sha: 0dde9c29be0f723a573977de51ee455bf3dfa03652730a74f9dd3b337e374d75
  - kind: registry
    name: wayland-sys
    version: 0.31.11
    sha: d8eab23fefc9e41f8e841df4a9c707e8a8c4ed26e944ef69297184de2785e3be
  - kind: registry
    name: web-sys
    version: 0.3.108
    sha: 9c9d4be7b2cd23cc3846041f92aad9858065ac34a8c384770c82e5f6a5a2f937
  - kind: registry
    name: web-time
    version: 1.1.0
    sha: 5a6580f308b1fad9207618087a65c04e7a10bc77e02c8e84e9b00dd4b12fa0bb
  - kind: registry
    name: web_atoms
    version: 0.2.6
    sha: ba8b815c1b593dc0baf78dd0f4fc8fdb2de53198fb1163738093e9a311c33fb3
  - kind: registry
    name: webpki-root-certs
    version: 1.0.12
    sha: 293198dcebfb821155b5092ab94b5a82ff180eddd7241df3bd6e66a4ffd1a585
  - kind: registry
    name: webpki-roots
    version: 1.0.12
    sha: 7265c9301c16a8711c992c2d8da90ee77ef54b1ed51482d6dfeb00dc756b1297
  - kind: registry
    name: weezl
    version: 0.1.12
    sha: a28ac98ddc8b9274cb41bb4d9d4d5c425b6020c50c46f25559911905610b4a88
  - kind: registry
    name: wide
    version: 0.7.33
    sha: 0ce5da8ecb62bcd8ec8b7ea19f69a51275e91299be594ea5cc6ef7819e16cd03
  - kind: registry
    name: widestring
    version: 1.2.1
    sha: 72069c3113ab32ab29e5584db3c6ec55d416895e60715417b5b883a357c3e471
  - kind: registry
    name: wildmatch
    version: 2.7.0
    sha: f18219fbd41a807dec044965d4106bb4fdb1d3a4b70aac4e5510aacc80a9f140
  - kind: registry
    name: winapi
    version: 0.3.9
    sha: 5c839a674fcd7a98952e593242ea400abe93992746761e38641405d28b00f419
  - kind: registry
    name: winapi-i686-pc-windows-gnu
    version: 0.4.0
    sha: ac3b87c63620426dd9b991e5ce0329eff545bccbbb34f3be09ff6fb6ab51b7b6
  - kind: registry
    name: winapi-util
    version: 0.1.11
    sha: c2a7b1c03c876122aa43f3020e6c3c3ee5c05081c9a00739faf7503aeba10d22
  - kind: registry
    name: winapi-x86_64-pc-windows-gnu
    version: 0.4.0
    sha: 712e227841d057c1ee1cd2fb22fa7e5a5461ae8e48fa2ca79ec42cfc1931183f
  - kind: registry
    name: windows
    version: 0.62.2
    sha: 527fadee13e0c05939a6a05d5bd6eec6cd2e3dbd648b9f8e447c6518133d8580
  - kind: registry
    name: windows-collections
    version: 0.3.2
    sha: 23b2d95af1a8a14a3c7367e1ed4fc9c20e0a26e79551b1454d72583c97cc6610
  - kind: registry
    name: windows-core
    version: 0.62.2
    sha: b8e83a14d34d0623b51dce9581199302a221863196a1dde71a7663a4c2be9deb
  - kind: registry
    name: windows-future
    version: 0.3.2
    sha: e1d6f90251fe18a279739e78025bd6ddc52a7e22f921070ccdc67dde84c605cb
  - kind: registry
    name: windows-implement
    version: 0.60.2
    sha: 053e2e040ab57b9dc951b72c264860db7eb3b0200ba345b4e4c3b14f67855ddf
  - kind: registry
    name: windows-interface
    version: 0.59.3
    sha: 3f316c4a2570ba26bbec722032c4099d8c8bc095efccdc15688708623367e358
  - kind: registry
    name: windows-link
    version: 0.100.0
    sha: 9b39de7c7fe78858b0144c50c3fc000bab3be17d5e9b85b1053871693c7f7415
  - kind: registry
    name: windows-link
    version: 0.101.0
    sha: f4e57b2aae53a240c62b65069a63eaf8d5fa747f5d0d8e670c5210a98847bce4
  - kind: registry
    name: windows-link
    version: 0.2.1
    sha: f0805222e57f7521d6a62e36fa9163bc891acd422f971defe97d64e70d0a4fe5
  - kind: registry
    name: windows-numerics
    version: 0.3.1
    sha: 6e2e40844ac143cdb44aead537bbf727de9b044e107a0f1220392177d15b0f26
  - kind: registry
    name: windows-registry
    version: 0.101.0
    sha: 12fbe4d85e19fcacc2735a3585205c4fb144b6a434db14d4c17919f2caca2ae7
  - kind: registry
    name: windows-result
    version: 0.101.0
    sha: a02baed928b12dbc90e3a37d1504af179d275e13427510f6bcded0607c9251a7
  - kind: registry
    name: windows-result
    version: 0.4.1
    sha: 7781fa89eaf60850ac3d2da7af8e5242a5ea78d1a11c49bf2910bb5a73853eb5
  - kind: registry
    name: windows-strings
    version: 0.101.0
    sha: 3301e29c2a308301e0e84fe4242684b1310864f3e15aba65b4ae41f1a44f7f95
  - kind: registry
    name: windows-strings
    version: 0.5.1
    sha: 7837d08f69c77cf6b07689544538e017c1bfcf57e34b4c0ff58e6c2cd3b37091
  - kind: registry
    name: windows-sys
    version: 0.101.0
    sha: eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c
  - kind: registry
    name: windows-sys
    version: 0.45.0
    sha: 75283be5efb2831d37ea142365f009c02ec203cd29a3ebecbc093d52315b66d0
  - kind: registry
    name: windows-sys
    version: 0.48.0
    sha: 677d2418bec65e3338edb076e806bc1ec15693c5d0104683f2efe857f61056a9
  - kind: registry
    name: windows-sys
    version: 0.52.0
    sha: 282be5f36a8ce781fad8c8ae18fa3f9beff57ec1b52cb3de0789201425d9a33d
  - kind: registry
    name: windows-sys
    version: 0.59.0
    sha: 1e38bc4d79ed67fd075bcc251a1c39b32a1776bbe92e5bef1f0bf1f8c531853b
  - kind: registry
    name: windows-sys
    version: 0.61.2
    sha: ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc
  - kind: registry
    name: windows-targets
    version: 0.42.2
    sha: 8e5180c00cd44c9b1c88adb3693291f1cd93605ded80c250a75d472756b4d071
  - kind: registry
    name: windows-targets
    version: 0.48.5
    sha: 9a2fa6e2155d7247be68c096456083145c183cbbbc2764150dda45a87197940c
  - kind: registry
    name: windows-targets
    version: 0.52.6
    sha: 9b724f72796e036ab90c1021d4780d4d3d648aca59e491e6b98e725b84e99973
  - kind: registry
    name: windows-threading
    version: 0.2.1
    sha: 3949bd5b99cafdf1c7ca86b43ca564028dfe27d66958f2470940f73d86d75b37
  - kind: registry
    name: windows_aarch64_gnullvm
    version: 0.42.2
    sha: 597a5118570b68bc08d8d59125332c54f1ba9d9adeedeef5b99b02ba2b0698f8
  - kind: registry
    name: windows_aarch64_gnullvm
    version: 0.48.5
    sha: 2b38e32f0abccf9987a4e3079dfb67dcd799fb61361e53e2882c3cbaf0d905d8
  - kind: registry
    name: windows_aarch64_gnullvm
    version: 0.52.6
    sha: 32a4622180e7a0ec044bb555404c800bc9fd9ec262ec147edd5989ccd0c02cd3
  - kind: registry
    name: windows_aarch64_msvc
    version: 0.42.2
    sha: e08e8864a60f06ef0d0ff4ba04124db8b0fb3be5776a5cd47641e942e58c4d43
  - kind: registry
    name: windows_aarch64_msvc
    version: 0.48.5
    sha: dc35310971f3b2dbbf3f0690a219f40e2d9afcf64f9ab7cc1be722937c26b4bc
  - kind: registry
    name: windows_aarch64_msvc
    version: 0.52.6
    sha: 09ec2a7bb152e2252b53fa7803150007879548bc709c039df7627cabbd05d469
  - kind: registry
    name: windows_i686_gnu
    version: 0.42.2
    sha: c61d927d8da41da96a81f029489353e68739737d3beca43145c8afec9a31a84f
  - kind: registry
    name: windows_i686_gnu
    version: 0.48.5
    sha: a75915e7def60c94dcef72200b9a8e58e5091744960da64ec734a6c6e9b3743e
  - kind: registry
    name: windows_i686_gnu
    version: 0.52.6
    sha: 8e9b5ad5ab802e97eb8e295ac6720e509ee4c243f69d781394014ebfe8bbfa0b
  - kind: registry
    name: windows_i686_gnullvm
    version: 0.52.6
    sha: 0eee52d38c090b3caa76c563b86c3a4bd71ef1a819287c19d586d7334ae8ed66
  - kind: registry
    name: windows_i686_msvc
    version: 0.42.2
    sha: 44d840b6ec649f480a41c8d80f9c65108b92d89345dd94027bfe06ac444d1060
  - kind: registry
    name: windows_i686_msvc
    version: 0.48.5
    sha: 8f55c233f70c4b27f66c523580f78f1004e8b5a8b659e05a4eb49d4166cca406
  - kind: registry
    name: windows_i686_msvc
    version: 0.52.6
    sha: 240948bc05c5e7c6dabba28bf89d89ffce3e303022809e73deaefe4f6ec56c66
  - kind: registry
    name: windows_x86_64_gnu
    version: 0.42.2
    sha: 8de912b8b8feb55c064867cf047dda097f92d51efad5b491dfb98f6bbb70cb36
  - kind: registry
    name: windows_x86_64_gnu
    version: 0.48.5
    sha: 53d40abd2583d23e4718fddf1ebec84dbff8381c07cae67ff7768bbf19c6718e
  - kind: registry
    name: windows_x86_64_gnu
    version: 0.52.6
    sha: 147a5c80aabfbf0c7d901cb5895d1de30ef2907eb21fbbab29ca94c5b08b1a78
  - kind: registry
    name: windows_x86_64_gnullvm
    version: 0.42.2
    sha: 26d41b46a36d453748aedef1486d5c7a85db22e56aff34643984ea85514e94a3
  - kind: registry
    name: windows_x86_64_gnullvm
    version: 0.48.5
    sha: 0b7b52767868a23d5bab768e390dc5f5c55825b6d30b86c844ff2dc7414044cc
  - kind: registry
    name: windows_x86_64_gnullvm
    version: 0.52.6
    sha: 24d5b23dc417412679681396f2b49f3de8c1473deb516bd34410872eff51ed0d
  - kind: registry
    name: windows_x86_64_msvc
    version: 0.42.2
    sha: 9aec5da331524158c6d1a4ac0ab1541149c0b9505fde06423b02f5ef0106b9f0
  - kind: registry
    name: windows_x86_64_msvc
    version: 0.48.5
    sha: ed94fce61571a4006852b7389a063ab983c02eb1bb37b47f8272ce92d06d9538
  - kind: registry
    name: windows_x86_64_msvc
    version: 0.52.6
    sha: 589f6da84c646204747d1270a2a5661ea66ed1cced2631d546fdfb155959f9ec
  - kind: registry
    name: winit
    version: 0.30.13
    sha: a6755fa58a9f8350bd1e472d4c3fcc25f824ec358933bba33306d0b63df5978d
  - kind: registry
    name: winnow
    version: 1.0.5
    sha: 8c3b93199df0ab874cdf0c6a94f0a0dc3423fe41f1cafb62b8bd7b1deb277aef
  - kind: registry
    name: wit-bindgen
    version: 0.57.1
    sha: 1ebf944e87a7c253233ad6766e082e3cd714b5d03812acc24c318f549614536e
  - kind: registry
    name: wmi
    version: 0.18.4
    sha: 7c81b85c57a57500e56669586496bf2abd5cf082b9d32995251185d105208b64
  - kind: registry
    name: writeable
    version: 0.6.4
    sha: 3ad82d2a33cdc9674dc7465672f271e096168fcdbe0f799d9e6db8c5892679dc
  - kind: registry
    name: ws_stream_wasm
    version: 0.7.5
    sha: 6c173014acad22e83f16403ee360115b38846fe754e735c5d9d3803fe70c6abc
  - kind: registry
    name: x11-dl
    version: 2.21.0
    sha: 38735924fedd5314a6e548792904ed8c6de6636285cb9fec04d5b1db85c1516f
  - kind: registry
    name: x11rb
    version: 0.13.2
    sha: 9993aa5be5a26815fe2c3eacfc1fde061fc1a1f094bf1ad2a18bf9c495dd7414
  - kind: registry
    name: x11rb
    version: 0.14.0
    sha: 5a8885a854a8bfdf87a301e53e41b17c5f8f33639903131338b997b1eb614f44
  - kind: registry
    name: x11rb-protocol
    version: 0.13.2
    sha: ea6fc2961e4ef194dcbfe56bb845534d0dc8098940c7e5c012a258bfec6701bd
  - kind: registry
    name: x11rb-protocol
    version: 0.14.0
    sha: acf4d1bc32aa46eec18caa634ec3cf4c05bfa151f12b93b510b15190f69a1ca8
  - kind: registry
    name: x25519-dalek
    version: 3.0.0
    sha: e7e8131a03190127fb2263afc72b322ecadae46b6ff8c6f399ff5d02f5559af6
  - kind: registry
    name: x509-parser
    version: 0.18.1
    sha: d43b0f71ce057da06bc0851b23ee24f3f86190b07203dd8f567d0b706a185202
  - kind: registry
    name: xcursor
    version: 0.3.12
    sha: 083a6e8d274c0502e7dc9b37f9bc26fdaf666efc9002c38815ea50d19a179aac
  - kind: registry
    name: xdg
    version: 3.0.0
    sha: 2fb433233f2df9344722454bc7e96465c9d03bff9d77c248f9e7523fe79585b5
  - kind: registry
    name: xkbcommon
    version: 0.8.0
    sha: 8d66ca9352cbd4eecbbc40871d8a11b4ac8107cfc528a6e14d7c19c69d0e1ac9
  - kind: registry
    name: xkbcommon
    version: 0.9.0
    sha: a7a974f48060a14e95705c01f24ad9c3345022f4d97441b8a36beb7ed5c4a02d
  - kind: registry
    name: xkbcommon-dl
    version: 0.4.2
    sha: d039de8032a9a8856a6be89cea3e5d12fdd82306ab7c94d74e6deab2460651c5
  - kind: registry
    name: xkeysym
    version: 0.2.1
    sha: b9cc00251562a284751c9973bace760d86c0276c471b4be569fe6b068ee97a56
  - kind: registry
    name: xml-rs
    version: 0.8.29
    sha: e450f9b2ed1dff33c94c12589a87338689467b9c4f5d8a5710bd09a847d2c8a7
  - kind: registry
    name: y4m
    version: 0.8.0
    sha: 7a5a4b21e1a62b67a2970e6831bc091d7b87e119e7f9791aef9702e3bef04448
  - kind: registry
    name: yasna
    version: 0.6.0
    sha: b5f6765e852b9b4dc8e2a76843e4d64d1cea8e79bcde0b6901aea8e7c7f08282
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
    name: zeroize_derive
    version: 1.5.0
    sha: 3c50655cbb0fe3fc43170059e702f1ce5e19b84cec58dc87b037a09935c2f328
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
    name: zgvariant
    version: 2.1.0
    sha: 1dd2b698bea4c6217c505a57ec23de2e70d962a5a86e4cb1350c0a4d415a8150
  - kind: registry
    name: zgvariant_derive
    version: 2.1.0
    sha: df55932184f645d5ae17102286d2a5bd5716388d5e91d836eae92faacbd1214c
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
    name: zune-inflate
    version: 0.2.56
    sha: f41c20b71bae2b388b396e3316503f6f3a02174633e33fa0f8bda9d8ecd3e7e1
  - kind: registry
    name: zune-jpeg
    version: 0.5.19
    sha: e39092388c778273591853da532df6a144145767ed5e4f7ab7c909e1bd59ca15
build-depends:
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/pkg-config.bst

depends:
- bluefin/gtk4-layer-shell.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libadwaita.bst
- gnome-build-meta.bst:sdk/librsvg.bst
- gnome-build-meta.bst:sdk/glycin.bst
- gnome-build-meta.bst:sdk/libsecret.bst
- gnome-build-meta.bst:sdk/libibus.bst
- gnome-build-meta.bst:core-deps/libgweather.bst
- gnome-build-meta.bst:core-deps/libcanberra.bst
- gnome-build-meta.bst:core-deps/colord.bst
- gnome-build-meta.bst:core-deps/xdg-sound-theme.bst
- gnome-build-meta.bst:core/gnome-session.bst
- gnome-build-meta.bst:core/gnome-settings-daemon.bst
- gnome-build-meta.bst:core/gnome-color-manager.bst
- freedesktop-sdk.bst:components/libinput.bst
- freedesktop-sdk.bst:components/libseat.bst
- freedesktop-sdk.bst:components/libdrm.bst
- freedesktop-sdk.bst:components/libxkbcommon.bst
- freedesktop-sdk.bst:components/wayland.bst
- freedesktop-sdk.bst:components/pipewire.bst
- freedesktop-sdk.bst:components/fontconfig.bst
- freedesktop-sdk.bst:components/xwayland.bst
- freedesktop-sdk.bst:components/geoclue.bst
- freedesktop-sdk.bst:components/linux-pam.bst
- freedesktop-sdk.bst:components/python3.bst
# Extensions that declare dbus-talk (Valent, BudsLink) do not start without it.
- freedesktop-sdk.bst:components/xdg-dbus-proxy.bst
# tuna-read-aloud speaks through libspiel's spiel tool.
- tuna/spiel/libspiel.bst

environment:
  TUNA_VERSION: v1.0.0-beta.3+main

config:
  build-commands:
  - |
    # Tuna's own extensions (docs/extensions.md), once the tracked source
    # has them.
    ports=""
    if grep -q '"crates/extension-ports"' Cargo.toml; then
      ports="-p tuna-extension-ports"
    fi
    # The opt-in agent features (tuna-os/ohio#237), once the tracked source
    # has them: the crash-to-agent service (tuna-desktop#1927), the tuna-mcp
    # server (#1920) and the dictation IBus engine (#1925). Also what adds
    # security keys to log in with.
    agents=""
    for crate in crash-agent:tuna-crash-agent mcp:tuna-mcp dictation:tuna-dictation read-aloud:tuna-read-aloud login-passkeys:tuna-login-passkeys; do
      if grep -q "\"crates/${crate%%:*}\"" Cargo.toml; then
        agents="$agents -p ${crate#*:}"
      fi
    done
    # The sound plugins Runa has PipeWire load, once the tracked source has
    # them: louder built-in speakers and microphone noise cancellation.
    audio=""
    for crate in speaker-dsp mic-dsp; do
      if grep -q "\"crates/$crate\"" Cargo.toml; then
        audio="$audio -p tuna-$crate"
      fi
    done
    cargo build --offline --frozen --release \
      -p tuna-compositor -p tuna-wallpaper-svg -p tuna-shell-host \
      -p tuna-x11-frames -p tuna-greeter -p tuna-identityd \
      -p tuna-extensions-app $ports $agents $audio

  install-commands:
  - |
    # tuna-desktop retired the tuna-shell-host binary (840a415a); its crate
    # still builds tuna-ibus-bridge, so -p tuna-shell-host stays above.
    for bin in tuna-compositor tuna-session tuna-ibus-bridge tuna-wallpaper-svg tuna-x11-frames tuna-greeter tuna-identityd; do
      install -Dm0755 "target/release/$bin" "%{install-root}%{bindir}/$bin"
    done
  - install -Dm0644 share/systemd/user/tuna-session.target "%{install-root}%{prefix}/lib/systemd/user/tuna-session.target"
  - install -Dm0644 share/systemd/user/tuna-greeter.service "%{install-root}%{prefix}/lib/systemd/user/tuna-greeter.service"
  # Tuna Accounts' identity service: D-Bus activation starts it through its
  # user unit, so nothing enables it (tuna-os/ohio#385).
  - install -Dm0644 share/systemd/user/tuna-identityd.service "%{install-root}%{prefix}/lib/systemd/user/tuna-identityd.service"
  - install -Dm0644 share/dbus-1/services/org.tunaos.Identity1.service "%{install-root}%{datadir}/dbus-1/services/org.tunaos.Identity1.service"
  - install -Dm0644 share/greeter/gnome-login.session.conf "%{install-root}%{datadir}/tuna-desktop/greeter/gnome-login.session.conf"
  # GNOME Initial Setup on Tuna (tuna-desktop #1431), as scripts/tuna-release
  # installs them. tuna/greeter.bst enables the drop-in.
  - install -Dm0644 share/systemd/user/tuna-initial-setup.service "%{install-root}%{prefix}/lib/systemd/user/tuna-initial-setup.service"
  - install -Dm0644 share/initial-setup/gnome-initial-setup.conf "%{install-root}%{datadir}/tuna-desktop/initial-setup/gnome-initial-setup.conf"
  - install -Dm0644 share/xdg-desktop-portal/portals/tuna.portal "%{install-root}%{datadir}/xdg-desktop-portal/portals/tuna.portal"
  - install -Dm0644 packaging/marlin/tuna-portals.conf "%{install-root}%{datadir}/xdg-desktop-portal/tuna-portals.conf"
  - |
    # The compositor as SaveRestore portal backend (tuna-desktop#3802).
    if [ -f share/xdg-desktop-portal/portals/tuna-session.portal ]; then
      install -Dm0644 share/xdg-desktop-portal/portals/tuna-session.portal \
        "%{install-root}%{datadir}/xdg-desktop-portal/portals/tuna-session.portal"
    fi
  - install -Dm0644 share/dbus-1/services/org.kde.StatusNotifierWatcher.service "%{install-root}%{datadir}/dbus-1/services/org.kde.StatusNotifierWatcher.service"
  - install -Dm0644 share/glib-2.0/schemas/org.tuna.shell.gschema.xml "%{install-root}%{datadir}/glib-2.0/schemas/org.tuna.shell.gschema.xml"
  # Tuna's own keys in Settings > Keyboard, the open-agent shortcut among
  # them, as packaging/arch/PKGBUILD installs them.
  - install -Dm0644 share/gnome-control-center/keybindings/50-tuna-shell.xml "%{install-root}%{datadir}/gnome-control-center/keybindings/50-tuna-shell.xml"
  # The opt-in agent features (tuna-os/ohio#237), as packaging/arch/PKGBUILD
  # installs them. Each is installed here and left off
  # (files/dconf/15-tuna-agents), except dictation, which is on by default
  # (tuna/dictation.bst). Each step is skipped while the tracked source
  # predates it.
  - |
    # Crash to agent (tuna-desktop#1927): tuna-session.target wants the unit,
    # which stays idle while org.tuna.shell default-agent is empty.
    if [ -x target/release/tuna-crash-agent ]; then
      install -Dm0755 target/release/tuna-crash-agent "%{install-root}%{bindir}/tuna-crash-agent"
      install -Dm0644 share/systemd/user/tuna-crash-agent.service \
        "%{install-root}%{prefix}/lib/systemd/user/tuna-crash-agent.service"
    fi
  - |
    # The coding-agent MCP server and Agent Skill (tuna-desktop#1920): no
    # agent's configuration is touched.
    if [ -x target/release/tuna-mcp ]; then
      install -Dm0755 target/release/tuna-mcp "%{install-root}%{bindir}/tuna-mcp"
      install -Dm0644 share/tuna-desktop/agent-skill/tuna-desktop/SKILL.md \
        "%{install-root}%{datadir}/tuna-desktop/agent-skill/tuna-desktop/SKILL.md"
      install -Dm0755 share/tuna-desktop/agent-skill/tuna-desktop/scripts/portal-screenshot.py \
        "%{install-root}%{datadir}/tuna-desktop/agent-skill/tuna-desktop/scripts/portal-screenshot.py"
    fi
  - |
    # Dictation (tuna-desktop#1925, #4045): on by default (tuna/dictation.bst).
    # The session prepares Hex at sign-in, and F9 makes this engine IBus's
    # global engine with no input source added.
    if [ -x target/release/tuna-dictation-engine ]; then
      install -Dm0755 target/release/tuna-dictation-engine "%{install-root}%{prefix}/libexec/tuna-dictation-engine"
      install -Dm0644 share/ibus/component/tuna-dictation.xml \
        "%{install-root}%{datadir}/ibus/component/tuna-dictation.xml"
      install -Dm0644 share/glib-2.0/schemas/org.tuna.dictation.gschema.xml \
        "%{install-root}%{datadir}/glib-2.0/schemas/org.tuna.dictation.gschema.xml"
    fi
  - |
    # Logging in and unlocking with a security key (docs/login-passkeys.md
    # there), which bluefin/pam-u2f.bst checks. Off until a person adds a key
    # in Settings. Its PAM service is its own, so the password's is untouched.
    if [ -x target/release/tuna-login-passkeys ]; then
      install -Dm0755 target/release/tuna-login-passkeys "%{install-root}%{prefix}/libexec/tuna-login-passkeys"
      install -Dm0644 share/polkit-1/actions/org.tuna.LoginPasskeys.policy \
        "%{install-root}%{datadir}/polkit-1/actions/org.tuna.LoginPasskeys.policy"
      install -Dm0644 share/pam.d/gdm-passkey "%{install-root}%{prefix}/lib/pam.d/gdm-passkey"
      install -Dm0755 share/shadow-maint/userdel-post.d/50-tuna-login-passkeys \
        "%{install-root}%{sysconfdir}/shadow-maint/userdel-post.d/50-tuna-login-passkeys"
    fi
  - |
    # Read Aloud (tuna-desktop#3565): D-Bus activated on the first Speak
    # Selection, it speaks through libspiel and never beside Orca.
    if [ -x target/release/tuna-read-aloud ]; then
      install -Dm0755 target/release/tuna-read-aloud "%{install-root}%{bindir}/tuna-read-aloud"
      install -Dm0644 share/systemd/user/tuna-read-aloud.service \
        "%{install-root}%{prefix}/lib/systemd/user/tuna-read-aloud.service"
      install -Dm0644 share/dbus-1/services/org.tuna.ReadAloud.service \
        "%{install-root}%{datadir}/dbus-1/services/org.tuna.ReadAloud.service"
      install -Dm0644 share/glib-2.0/schemas/org.tuna.speech.gschema.xml \
        "%{install-root}%{datadir}/glib-2.0/schemas/org.tuna.speech.gschema.xml"
    fi
  - |
    # The sound plugins, where Runa looks for them. Both stay off until the
    # person turns them on in Settings > Sound.
    if [ -f target/release/libtuna_speaker_dsp.so ]; then
      install -Dm0755 target/release/libtuna_speaker_dsp.so \
        "%{install-root}%{prefix}/libexec/tuna-audio/libtuna_speaker_dsp.so"
    fi
    if [ -f target/release/libtuna_mic_dsp.so ]; then
      install -Dm0755 target/release/libtuna_mic_dsp.so \
        "%{install-root}%{prefix}/libexec/tuna-audio/libtuna_mic_dsp.so"
      TUNA_MIC_MODEL_SRC=mic-model scripts/tuna-mic-model "%{install-root}%{prefix}/libexec/tuna-audio"
    fi
  - install -Dm0755 packaging/marlin/tuna-geoclue-agent-policy "%{install-root}%{prefix}/libexec/tuna-geoclue-agent-policy"
  - install -d "%{install-root}%{datadir}/tuna-desktop/icons"
  - cp -a share/tuna-desktop/icons/. "%{install-root}%{datadir}/tuna-desktop/icons/"
  - install -Dm0644 share/pam.d/tuna-lock "%{install-root}%{sysconfdir}/pam.d/tuna-lock"
  - install -Dm0644 share/pam.d/tuna-lock-fingerprint "%{install-root}%{sysconfdir}/pam.d/tuna-lock-fingerprint"
  - install -Dm0644 LICENSE "%{install-root}%{datadir}/licenses/tuna-desktop/LICENSE"
  # Extensions (docs/extensions.md): the Extensions window and Tuna's own
  # extensions, as packaging/arch/PKGBUILD installs them. The ports of
  # Dakota's GNOME Shell extensions are tuna/ohio-extensions.bst's.
  - |
    install -Dm0755 target/release/tuna-extensions "%{install-root}%{bindir}/tuna-extensions"
    install -Dm0644 share/applications/org.tuna.Extensions.desktop \
      "%{install-root}%{datadir}/applications/org.tuna.Extensions.desktop"
    install -Dm0644 share/icons/hicolor/scalable/apps/org.tuna.Extensions.svg \
      "%{install-root}%{datadir}/icons/hicolor/scalable/apps/org.tuna.Extensions.svg"
    install -Dm0644 share/dbus-1/services/org.tuna.Extensions.service \
      "%{install-root}%{datadir}/dbus-1/services/org.tuna.Extensions.service"
    install -Dm0644 share/gnome-shell/search-providers/org.tuna.Extensions.search-provider.ini \
      "%{install-root}%{datadir}/gnome-shell/search-providers/org.tuna.Extensions.search-provider.ini"
    # Ohio builds these itself (tuna/ohio-extensions.bst). Drop this once the
    # tracked source no longer has them.
    for moved in Valent:valent BudsLink:budslink CommandMenu:command-menu \
      Syncthing:syncthing PowerStatus:power-status Tailscale:tailscale; do
      id="org.tuna.extensions.${moved%%:*}"
      rm -f "target/release/tuna-ext-${moved#*:}" "share/tuna/extensions/$id.toml"
      rm -rf "share/tuna/extensions/screenshots/$id"
    done
    rm -f share/tuna/extensions/schemas/org.gnome.shell.extensions.*.gschema.xml \
      share/tuna/extensions/schemas/org.tuna.extensions.valent.gschema.xml \
      share/tuna/extensions/schemas/org.tuna.extensions.power-status.gschema.xml \
      share/tuna/extensions/icons/hicolor/scalable/status/tailscale-symbolic.svg
    for port in target/release/tuna-ext-*; do
      [ -x "$port" ] && [ -f "$port" ] || continue
      install -Dm0755 "$port" "%{install-root}%{prefix}/libexec/tuna-extensions/$(basename "$port")"
    done
    for manifest in share/tuna/extensions/*.toml; do
      [ -e "$manifest" ] || continue
      install -Dm0644 "$manifest" "%{install-root}%{datadir}/tuna/extensions/$(basename "$manifest")"
    done
    for schema in share/tuna/extensions/schemas/*.gschema.xml; do
      [ -e "$schema" ] || continue
      install -Dm0644 "$schema" "%{install-root}%{datadir}/tuna/extensions/schemas/$(basename "$schema")"
    done
    # Extension icons (a hicolor tree the shell searches after the user's
    # theme), e.g. the Tailscale logo for its status indicator (tuna-desktop#1649).
    if [ -d share/tuna/extensions/icons ]; then
      install -d "%{install-root}%{datadir}/tuna/extensions/icons"
      cp -a share/tuna/extensions/icons/. "%{install-root}%{datadir}/tuna/extensions/icons/"
    fi
    # The listing pictures the manifests name.
    if [ -d share/tuna/extensions/screenshots ]; then
      install -d "%{install-root}%{datadir}/tuna/extensions/screenshots"
      cp -a share/tuna/extensions/screenshots/. "%{install-root}%{datadir}/tuna/extensions/screenshots/"
    fi

public:
  bst:
    integration-commands:
    - glib-compile-schemas %{datadir}/glib-2.0/schemas
    # The extensions' private schema directory (docs/extensions.md).
    - |
      if [ -d %{datadir}/tuna/extensions/schemas ]; then
        glib-compile-schemas --strict %{datadir}/tuna/extensions/schemas
      fi
