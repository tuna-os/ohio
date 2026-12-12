# Opens .flatpakrepo files (application/vnd.flatpak.repo), which nothing in
# Ohio handles: there is no GNOME Software, and Bazaar declares no handler
# (tuna-os/ohio#109; upstream request drafted for gitlab.gnome.org/World/bazaar).
# It asks first, showing the remote's name, address and signing key
# fingerprint, refuses unsigned remotes and the tuna-os remote, then runs
# `flatpak remote-add --from` on its own copy of what it showed. Drop it once
# Bazaar handles these files.
kind: manual

sources:
- kind: local
  path: files/tuna/flatpakrepo

build-depends:
- core/sandbox-tools.bst

depends:
- gnome-build-meta.bst:sdk/pygobject.bst
- gnome-build-meta.bst:sdk/libadwaita.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm755 ohio-flatpakrepo-handler "%{install-root}%{prefix}/libexec/ohio-flatpakrepo-handler"
  - install -Dm644 org.tunaos.ohio.FlatpakRepo.desktop "%{install-root}%{datadir}/applications/org.tunaos.ohio.FlatpakRepo.desktop"
