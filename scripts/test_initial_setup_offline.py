"""The offline banner of GNOME Initial Setup (patches/gnome-initial-setup, #511).

The banner is compiled from the patch itself and driven offline and online with
a fake GNetworkMonitor. That needs a C compiler, the libadwaita headers and a
display (xvfb-run); without them it is skipped, unless OHIO_GTK_TESTS=required.
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCHES = ROOT / "patches/gnome-initial-setup"
SOURCES = ("gis-offline-banner.c", "gis-offline-banner.h")

HARNESS = r'''
#include "gis-offline-banner.h"

typedef struct { GObject parent; gboolean available; } FakeMonitor;
typedef struct { GObjectClass parent; } FakeMonitorClass;

static gboolean fake_init (GInitable *i, GCancellable *c, GError **e) { return TRUE; }
static void initable_init (GInitableIface *iface) { iface->init = fake_init; }
static void monitor_init (GNetworkMonitorInterface *iface) {}

G_DEFINE_TYPE_WITH_CODE (FakeMonitor, fake_monitor, G_TYPE_OBJECT,
                         G_IMPLEMENT_INTERFACE (G_TYPE_INITABLE, initable_init)
                         G_IMPLEMENT_INTERFACE (G_TYPE_NETWORK_MONITOR, monitor_init))

static void
get_property (GObject *object, guint id, GValue *value, GParamSpec *pspec)
{
  if (id == 1)
    g_value_set_boolean (value, ((FakeMonitor *) object)->available);
}

static void
fake_monitor_class_init (FakeMonitorClass *klass)
{
  GObjectClass *object_class = G_OBJECT_CLASS (klass);

  object_class->get_property = get_property;
  g_object_class_override_property (object_class, 1, "network-available");
  g_object_class_override_property (object_class, 2, "network-metered");
  g_object_class_override_property (object_class, 3, "connectivity");
}

static void fake_monitor_init (FakeMonitor *self) {}

static void
report (const char *state, GtkWidget *banner)
{
  g_print ("%s=%d\n", state, adw_banner_get_revealed (ADW_BANNER (banner)));
}

static void
set_available (FakeMonitor *monitor, gboolean available)
{
  monitor->available = available;
  g_signal_emit_by_name (monitor, "network-changed", available);
}

int
main (void)
{
  adw_init ();

  FakeMonitor *offline = g_object_new (fake_monitor_get_type (), NULL);
  GtkWidget *banner = g_object_ref_sink (gis_offline_banner_new (G_NETWORK_MONITOR (offline)));
  report ("starts-offline", banner);
  set_available (offline, TRUE);
  report ("connects", banner);
  set_available (offline, FALSE);
  report ("disconnects", banner);
  g_print ("title=%s\n", adw_banner_get_title (ADW_BANNER (banner)));

  /* A network change after the window is gone must not touch the banner. */
  g_object_unref (banner);
  set_available (offline, TRUE);

  FakeMonitor *online = g_object_new (fake_monitor_get_type (), NULL);
  online->available = TRUE;
  banner = g_object_ref_sink (gis_offline_banner_new (G_NETWORK_MONITOR (online)));
  report ("starts-online", banner);
  return 0;
}
'''


def patch_text():
    return "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))


def new_file(name):
    """The content of a file the patch queue creates."""
    match = re.search(
        rf"^\+\+\+ b/gnome-initial-setup/{re.escape(name)}\n@@ -0,0 [^\n]*\n((?:\+[^\n]*\n)+)",
        patch_text(), re.M)
    if not match:
        raise AssertionError(f"no patch adds {name}")
    return "".join(line[1:] for line in match[1].splitlines(keepends=True))


def missing_tools():
    if not all(map(shutil.which, ("cc", "pkg-config", "xvfb-run"))):
        return "needs cc, pkg-config and xvfb-run"
    if subprocess.run(["pkg-config", "--exists", "libadwaita-1 >= 1.3"], check=False).returncode:
        return "needs the libadwaita headers"
    return None


class OfflineBanner(unittest.TestCase):
    def run_banner(self):
        missing = missing_tools()
        if missing:
            if os.environ.get("OHIO_GTK_TESTS") == "required":
                self.fail(missing)
            self.skipTest(missing)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        build = pathlib.Path(tmp.name)
        for name in SOURCES:
            (build / name).write_text(new_file(name))
        (build / "config.h").write_text('#define GETTEXT_PACKAGE "gnome-initial-setup"\n')
        (build / "harness.c").write_text(HARNESS)
        flags = subprocess.run(["pkg-config", "--cflags", "--libs", "libadwaita-1"],
                               check=True, capture_output=True, text=True).stdout.split()
        subprocess.run(["cc", "-Werror=implicit-function-declaration", "-I.", "harness.c",
                        SOURCES[0], "-o", "harness", *flags], cwd=build, check=True, timeout=300)
        output = subprocess.run(["xvfb-run", "-a", str(build / "harness")], check=True,
                                capture_output=True, text=True, timeout=60).stdout
        return dict(line.split("=", 1) for line in output.splitlines() if "=" in line)

    def test_shown_offline_and_hidden_online(self):
        state = self.run_banner()
        self.assertEqual(state["starts-offline"], "1")
        self.assertEqual(state["connects"], "0")
        self.assertEqual(state["disconnects"], "1")
        self.assertEqual(state["starts-online"], "0")
        for words in ("Online accounts", "AI sign-in", "location", "finish setup"):
            self.assertIn(words, state["title"])

    def test_the_assistant_shows_it_above_every_page(self):
        self.assertIn("+  gtk_box_prepend (GTK_BOX (assistant), assistant->offline_banner);", patch_text())
        self.assertIn("+  gis_offline_banner_retranslate (assistant->offline_banner);", patch_text())
        self.assertIn("+    'gis-offline-banner.c',", patch_text())

    def test_it_leaves_next_and_skip_alone(self):
        source = new_file(SOURCES[0])
        for call in ("set_complete", "set_skippable", "set_sensitive"):
            self.assertNotIn(call, source)

    def test_the_screenshot_walk_does_not_read_it_as_a_page_title(self):
        """initial-setup-walk.sh OCRs the top of the screen, banner included."""
        walk = (ROOT / "scripts/initial-setup-walk.sh").read_text()
        # page() reads the new-account pages; look() orders "online accounts"
        # after the other first-login titles.
        page = walk.split("\npage() {", 1)[1].split("\n}", 1)[0]
        titles = re.findall(r'"([a-z. ]+):[a-z-]+"', page)
        self.assertIn("time zone", titles)
        literals = re.search(r'_\(((?:\s*"[^"]*")+)\)', new_file(SOURCES[0]))[1]
        text = "".join(re.findall(r'"([^"]*)"', literals))
        for title in titles:
            self.assertIsNone(re.search(title, text, re.I), title)


if __name__ == "__main__":
    unittest.main()
