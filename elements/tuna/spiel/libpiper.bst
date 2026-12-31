# libpiper, the Piper engine library from piper1-gpl (OHF-Voice), built for
# speech-provider-piper.bst. Everything installs under a private prefix,
# %{libpiper-prefix}: the unversioned libpiper.so, the ONNX Runtime it links
# (libonnxruntime.so.1), and the espeak-ng-data of the eSpeak NG built into
# it, which must match that build and would clash with the system
# espeak-ng's. The provider finds them through its rpath.
#
# libpiper's CMake clones eSpeak NG and open_jtalk and downloads ONNX Runtime
# at configure time. Here they are pinned sources: the two checkouts are
# placed where its ExternalProject steps would clone them, with the clone
# removed, and ONNX Runtime comes from Microsoft's NuGet package, at the
# version and checksum libpiper's CMakeLists.txt pins, passed as
# ONNXRUNTIME_DIR.
kind: manual

sources:
- kind: git_repo
  url: github:OHF-Voice/piper1-gpl.git
  track: v*
  ref: v1.9.3-0-g1b1c60ceee4f1c861f1159aaae03d05050c2999c
# The commit libpiper/CMakeLists.txt pins (ExternalProject espeak_ng_external).
- kind: git_repo
  directory: _deps/espeak-ng
  url: github:espeak-ng/espeak-ng.git
  ref: 1.52.0-67-g212928b394a96e8fd2096616bfd54e17845c48f6
# The commit libpiper/CMakeLists.txt pins (ExternalProject openjtalk_external).
- kind: git_repo
  directory: _deps/open_jtalk
  url: github:tsukumijima/open_jtalk.git
  ref: 4a1ef70897689d2ee6b8f9be35454a3a4b15b289
- kind: remote
  url: nuget:v3-flatcontainer/microsoft.ml.onnxruntime/1.22.0/microsoft.ml.onnxruntime.1.22.0.nupkg
  ref: d571e63a2329baacb713f441e65ad75284de354db6e1ac435fe4bebbb417986a
  filename: onnxruntime.nupkg

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/git.bst
# eSpeak NG's CMake fetches sonic from the network unless it finds one.
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/sonic.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  libpiper-prefix: '%{prefix}/lib/speech-provider-piper'
  (?):
  - arch == "x86_64":
      onnxruntime-rid: linux-x64
  - arch == "aarch64":
      onnxruntime-rid: linux-arm64

config:
  build-commands:
  # ONNX Runtime laid out as libpiper's CMake lays out its download:
  # include/, and lib/ with the file names the library's soname refers to.
  - |
    python3 - <<'PY'
    import os, zipfile
    archive = zipfile.ZipFile("onnxruntime.nupkg")
    native = "runtimes/%{onnxruntime-rid}/native/"
    for name in archive.namelist():
        if name.startswith("build/native/include/") and not name.endswith("/"):
            dest = os.path.join("_ort/include", name[len("build/native/include/"):])
        elif name.startswith(native) and name.endswith(".so"):
            dest = os.path.join("_ort/lib", os.path.basename(name))
        elif name in ("LICENSE", "ThirdPartyNotices.txt"):
            dest = os.path.join("_ort", name)
        else:
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(archive.read(name))
    PY
    mv _ort/lib/libonnxruntime.so _ort/lib/libonnxruntime.so.1.22.0
    ln -s libonnxruntime.so.1.22.0 _ort/lib/libonnxruntime.so.1
    ln -s libonnxruntime.so.1 _ort/lib/libonnxruntime.so

  - |
    mkdir -p _build/espeak_ng/src _build/open_jtalk/src
    cp -a _deps/espeak-ng _build/espeak_ng/src/espeak_ng_external
    cp -a _deps/open_jtalk _build/open_jtalk/src/openjtalk_external
    python3 - <<'PY'
    import re
    path = "libpiper/CMakeLists.txt"
    text = open(path).read()
    for repo in ("https://github.com/espeak-ng/espeak-ng.git",
                 "https://github.com/tsukumijima/open_jtalk.git"):
        text, count = re.subn(
            r"GIT_REPOSITORY " + re.escape(repo) + r"\n(?:\s*#[^\n]*\n)*\s*GIT_TAG [0-9a-f]{40}[^\n]*\n",
            'DOWNLOAD_COMMAND ""\n', text)
        assert count == 1, repo
    open(path, "w").write(text)
    PY

  - |
    cmake -S libpiper -B _build -G Ninja \
      -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX="%{libpiper-prefix}" \
      -DCMAKE_INSTALL_LIBDIR=lib \
      -DONNXRUNTIME_DIR="$PWD/_ort" \
      -DCMAKE_INSTALL_RPATH='$ORIGIN'
    cmake --build _build

  install-commands:
  - DESTDIR="%{install-root}" cmake --install _build
  # piper_exe has no rpath and a build-tree espeak-ng-data path; the provider links libpiper directly.
  - rm -f "%{install-root}%{libpiper-prefix}/bin/piper_exe"
  - rmdir --ignore-fail-on-non-empty "%{install-root}%{libpiper-prefix}/bin"
  # GNUInstallDirs picks lib64 for a prefix outside /usr on a non-Debian
  # system; the provider links and finds libpiper in <prefix>/lib.
  - test -e "%{install-root}%{libpiper-prefix}/lib/libpiper.so"
  - test -e "%{install-root}%{libpiper-prefix}/lib/libonnxruntime.so.1"
  - test -d "%{install-root}%{libpiper-prefix}/share/espeak-ng-data"
  - install -Dm0644 COPYING "%{install-root}%{datadir}/licenses/libpiper/COPYING"
  - install -Dm0644 _deps/espeak-ng/COPYING "%{install-root}%{datadir}/licenses/libpiper/espeak-ng/COPYING"
  - install -Dm0644 _deps/espeak-ng/COPYING.UCD "%{install-root}%{datadir}/licenses/libpiper/espeak-ng/COPYING.UCD"
  - install -Dm0644 _deps/open_jtalk/src/COPYING "%{install-root}%{datadir}/licenses/libpiper/open_jtalk/COPYING"
  - install -Dm0644 _ort/LICENSE "%{install-root}%{datadir}/licenses/libpiper/onnxruntime/LICENSE"
  - install -Dm0644 _ort/ThirdPartyNotices.txt "%{install-root}%{datadir}/licenses/libpiper/onnxruntime/ThirdPartyNotices.txt"
