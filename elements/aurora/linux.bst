kind: manual
description: |
  Aurora Silicon's Linux kernel for Apple Silicon (aarch64 only). Replaces
  components/linux.bst when built with `-o aurora true`; see docs/aurora.md.

# The commit and the config are the pair Aurora ships: linux-aurora in
# fedora-aurora, alarm-aurora and nixos-aurora packages this commit (7.4.0
# aurora29), and nixos-aurora kernel/config is its resolved configuration
# (kernel/provenance.json). Bump both together, with patches/aurora/bindgen and
# the boot chain (aurora/aura.bst, aurora/uboot.bst) from the same release.

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/bc.bst
- freedesktop-sdk.bst:components/bison.bst
- freedesktop-sdk.bst:components/cpio.bst
- freedesktop-sdk.bst:components/flex.bst
- freedesktop-sdk.bst:components/gzip.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/openssl.bst
- freedesktop-sdk.bst:components/pahole.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/rsync.bst
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/rust-src.bst
- freedesktop-sdk.bst:components/util-linux.bst
- freedesktop-sdk.bst:components/zstd.bst
- aurora/bindgen.bst

variables:
  indep-libdir: '%{prefix}/lib'
  # Modules are stripped by kbuild (INSTALL_MOD_STRIP=1); leave the rest alone.
  strip-binaries: ''
  optimize-debug: false
  # Aurora builds with LLVM. The release string is <version>-aurora.
  kmake: >-
    make LLVM=1 ARCH=arm64 LOCALVERSION=-aurora
    BINDGEN=%{libexecdir}/aurora/bindgen

environment:
  # compile.h has a hardcoded timestamp; seed it for reproducibility.
  KBUILD_BUILD_TIMESTAMP: 'Thu Nov 10 15:00:00 UTC 2011'
  KBUILD_BUILD_USER: 'tomjon'
  RUSTC_BOOTSTRAP: '1'
  MAXJOBS: "%{max-jobs}"

environment-nocache:
- MAXJOBS

config:
  configure-commands:
  - |
    cp nixos-aurora/kernel/config .config
    scripts/kconfig/merge_config.sh -m .config arch/arm64/configs/asahi.config ohio.config
    %{kmake} olddefconfig
    %{kmake} rustavailable

  # Every line of ohio.config has to survive olddefconfig.
  - |
    bad=0
    while read -r line; do
      case "${line}" in
        CONFIG_*=*)
          grep -qxF "${line}" .config || { echo "Missing ${line}" >&2; bad=1; }
          ;;
        "# CONFIG_"*" is not set")
          symbol=${line#\# }
          if grep -q "^${symbol%% *}=" .config; then
            echo "Still set: ${symbol%% *}" >&2
            bad=1
          fi
          ;;
      esac
    done <ohio.config
    [ "${bad}" = 0 ]

  build-commands:
  - |
    %{kmake} -j"${MAXJOBS}" Image modules dtbs

  install-commands:
  - |
    release=$(%{kmake} -s kernelrelease)
    moddir="%{install-root}%{indep-libdir}/modules/${release}"
    install -Dm644 arch/arm64/boot/Image "${moddir}/vmlinuz"
    install -Dm644 vmlinux "${moddir}/vmlinux"
    install -Dm644 System.map "${moddir}/System.map"
    install -Dm644 .config "${moddir}/config"
    ZSTD_CLEVEL=19 %{kmake} -j1 INSTALL_MOD_PATH="%{install-root}%{prefix}" INSTALL_MOD_STRIP=1 modules_install
    %{kmake} -j1 INSTALL_DTBS_PATH="${moddir}/dtbs" dtbs_install
    test -s "${moddir}/dtbs/apple/t8103-j274.dtb"
    # update-aura reads the trees from dtb, and the DT ABI generation from
    # dtb-abi (fedora-aurora packages/kernel-aurora/dtb-abi: bump with the
    # kernel).
    ln -s dtbs "${moddir}/dtb"
    echo 1 >"${moddir}/dtb-abi"

  # Headers for out-of-tree module builds, as in core/linux-fdsdk.bst.
  - |
    release=$(%{kmake} -s kernelrelease)
    targetdir="%{install-root}%{prefix}/src/linux-${release}"
    rm "%{install-root}%{indep-libdir}/modules/${release}"/build
    for file in Makefile Module.symvers .config arch/arm64/include arch/arm64/Makefile scripts include; do
      install -d "$(dirname "${targetdir}/${file}")"
      cp -aT "${file}" "${targetdir}/${file}"
    done
    ln -sr "${targetdir}" "%{install-root}%{indep-libdir}/modules/${release}/build"

  - |
    %{install-extra}

public:
  bst:
    split-rules:
      devel:
        (>):
        - '%{indep-libdir}/modules/*/System.map'
        - '%{indep-libdir}/modules/*/vmlinux'
    overlap-whitelist:
    - "%{project_licensedir}"
    - "%{project_licensedir}/**"

sources:
- kind: tar
  url: github_files:aurora-silicon/linux/archive/9a13b0f009c125d7077fddde33f5e1a4610bc32a.tar.gz
  ref: b37fe607e354b9ea553348001caf06a6df47ddd596da1a9d057e466bb4f37c7c
- kind: tar
  url: github_files:aurora-silicon/nixos-aurora/archive/2351c40a269850ae2ba4a838223f78d297d26704.tar.gz
  directory: nixos-aurora
  ref: 9cbbece13cf8cad2e83e80dfe1640b2bec4b549177e4770b7e651ba87dca25f0
- kind: local
  path: files/aurora/linux/ohio.config
