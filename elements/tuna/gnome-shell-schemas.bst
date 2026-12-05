# GNOME Shell's settings schemas without GNOME Shell. Tuna Desktop reads
# org.gnome.shell (favorite-apps for the dock, app-picker-layout for the app
# grid) and its keybindings, weather and world-clocks children, as GNOME
# Shell does; without the schema the dock falls back to GNOME's built-in
# favourites and cannot pin an app. The schema comes from the gnome-shell
# release gnome-build-meta's core/gnome-shell.bst builds (51.1, GPL-2.0-or-
# later), filled in the way its data/meson.build does: GNOME's default dash
# and app grid. tuna/branding.bst sets Ohio's own favourites as an override.
# The 00_org.gnome.shell override, which holds only [org.gnome.mutter:GNOME],
# ships with Mutter's schema in tuna/gnome-keybinding-schemas.bst: it keeps
# Tuna's workspace and focus defaults GNOME's once that schema is installed.
kind: manual

sources:
- kind: tar
  url: gnome_downloads:gnome-shell/51/gnome-shell-51.1.tar.xz
  ref: c1eb08d9651a567ed5d9b2791371f1898e657cf45e75e1d88adefbab807977d6

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    cd data
    python3 - <<'PY'
    import subprocess
    def apps(*args):
        return subprocess.run(["python3", "../build-aux/generate-app-list.py", *args],
                              check=True, capture_output=True, text=True).stdout
    text = open("org.gnome.shell.gschema.xml.in").read()
    for key, value in (("@GETTEXT_PACKAGE@", "gnome-shell"),
                       ("@DASH_APPS@", apps("default-apps/dash.txt")),
                       ("@APP_GRID_APPS@", apps("--pages", "default-apps/app-grid.txt"))):
        assert key in text, key
        text = text.replace(key, value)
    assert "@" not in text, "unfilled placeholder"
    open("org.gnome.shell.gschema.xml", "w").write(text)
    PY
    install -Dm644 org.gnome.shell.gschema.xml \
      "%{install-root}%{datadir}/glib-2.0/schemas/org.gnome.shell.gschema.xml"
    install -Dm644 ../COPYING "%{install-root}%{datadir}/licenses/gnome-shell-schemas/COPYING"
