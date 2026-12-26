# Oh My Pi (`omp`, can1357/oh-my-pi), the coding agent behind Agents
# (tuna/agents.bst) and Initial Setup's provider sign-in
# (tuna/gnome-initial-setup.bst). The upstream release binary, pinned to the
# checksums the release publishes in SHA256SUMS.txt; scripts/update_sources.py
# moves the x86_64 binary and LICENSE together. Installing it runs nothing:
# no agent is chosen until the person picks one (files/dconf/15-tuna-agents).
kind: manual

sources:
- kind: remote
  filename: omp
  (?):
  - arch == "x86_64":
      url: github_files:can1357/oh-my-pi/releases/download/v19.8.14/omp-linux-x64
      ref: 91383cac9bee60ff5c4c8434a4121766828c4b1e2639c5ef4e0a85637c6a725a
  - arch == "aarch64":
      url: github_files:can1357/oh-my-pi/releases/download/v19.7.0/omp-linux-arm64
      ref: 00f305e4c1f233ff96893ed0c2483a00caa2b73277da087e3d6284c4c9372435
- kind: remote
  url: github_files:can1357/oh-my-pi/releases/download/v19.8.14/LICENSE
  filename: LICENSE
  ref: 16c45f9d667442781f03fa198914cc39abcaa48ec5ed8f644643e554ca2fbf63

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  # A single-file executable with its payload appended: stripping breaks it.
  strip-binaries: ""

config:
  install-commands:
  - install -Dm755 omp "%{install-root}%{bindir}/omp"
  - install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/omp/LICENSE"
