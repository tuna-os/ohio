# Ohio's integration of GNOME services with Tuna's session, where Dakota
# relies on GNOME Shell and gnome-session (files/tuna/integration/):
#
# - GeoClue admits Tuna's shell as its location agent. tuna-desktop ships
#   tuna-geoclue-agent-policy to do this at image build, but it reads the
#   GeoClue package's checksums from a pacman, dpkg, rpm or portage database,
#   and a BuildStream image has none.
# - The LocalSearch indexer (Tracker3.Miner.Files) starts in a Tuna session.
# - Adwaita Sans and Adwaita Mono are the default sans-serif and monospace
#   fonts, as on Fedora, instead of DejaVu.
# - uresourced protects the active desktop with larger memory floors
#   (uresourced.conf): Tuna's session lives in session.slice.
kind: manual

sources:
- kind: local
  path: files/tuna/integration

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

depends:
- freedesktop-sdk.bst:components/geoclue.bst
- freedesktop-sdk.bst:components/fontconfig.bst
# Workaround: localsearch's mediainfo extractor needs libmediainfo at run time,
# but on gnome-51 localsearch.bst only build-depends on it (#586). Listed here
# rather than patched into the junction, which would give localsearch and
# everything above it keys no cache has. Remove once the junction's
# localsearch.bst depends on it, as on master:
# https://gitlab.gnome.org/GNOME/gnome-build-meta/-/merge_requests/5076
- gnome-build-meta.bst:core-deps/libmediainfo.bst
- gnome-build-meta.bst:core-deps/localsearch.bst
- gnome-build-meta.bst:sdk/adwaita-fonts.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm0644 geoclue-tuna-shell-agent.conf "%{install-root}%{sysconfdir}/geoclue/conf.d/00-tuna-shell-agent.conf"
  - install -Dm0644 localsearch-session-class.conf "%{install-root}%{prefix}/lib/systemd/user/localsearch-3.service.d/50-ohio-session-class.conf"
  - install -Dm0644 56-ohio-adwaita-fonts.conf "%{install-root}%{datadir}/fontconfig/conf.avail/56-ohio-adwaita-fonts.conf"
  - mkdir -p "%{install-root}%{sysconfdir}/fonts/conf.d"
  - ln -s ../../../usr/share/fontconfig/conf.avail/56-ohio-adwaita-fonts.conf "%{install-root}%{sysconfdir}/fonts/conf.d/56-ohio-adwaita-fonts.conf"
  - install -Dm0644 uresourced.conf "%{install-root}%{datadir}/ohio/uresourced.conf"

public:
  bst:
    integration-commands:
    # uresourced's own element ships /etc/uresourced.conf; replace it after
    # staging rather than overlap the file.
    - install -m0644 /usr/share/ohio/uresourced.conf /etc/uresourced.conf
