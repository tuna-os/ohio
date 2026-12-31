"""One "All done" page from GNOME Initial Setup (patches/gnome-initial-setup, #533).

The check is compiled from the patch and driven with stubs for the driver, so
it needs only a C compiler and the GLib headers; without them it is skipped,
unless OHIO_GTK_TESTS=required.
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
FUNCTION = "finish_if_summary_seen"

HARNESS = r'''
#include <glib.h>

typedef enum { GIS_DRIVER_MODE_NEW_USER, GIS_DRIVER_MODE_EXISTING_USER } GisDriverMode;
typedef struct { GisDriverMode mode; } GisDriver;

#define G_APPLICATION(driver) (driver)
#define g_application_quit(driver) g_print ("quit ")
static GisDriverMode gis_driver_get_mode (GisDriver *driver) { return driver->mode; }
static void gis_ensure_stamp_files (GisDriver *driver) { g_print ("stamps "); }

#include "function.c"

int
main (int argc, char **argv)
{
  GisDriver driver = { g_str_equal (argv[1], "existing-user")
                       ? GIS_DRIVER_MODE_EXISTING_USER : GIS_DRIVER_MODE_NEW_USER };
  gboolean finished = finish_if_summary_seen (&driver);

  g_print ("finished=%d\n", finished);
  return 0;
}
'''


def patch_text():
    return "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))


class SummaryOnce(unittest.TestCase):
    def function(self):
        match = re.search(
            rf"^\+static gboolean\n\+{FUNCTION} \(.*?^\+\}}\n", patch_text(), re.M | re.S)
        self.assertIsNotNone(match, f"no patch adds {FUNCTION}")
        return "".join(line[1:] for line in match[0].splitlines(keepends=True))

    def run_check(self, mode, seen):
        function = self.function()
        flags = None
        if shutil.which("cc") and shutil.which("pkg-config"):
            result = subprocess.run(["pkg-config", "--cflags", "--libs", "glib-2.0"],
                                    capture_output=True, text=True)
            flags = result.stdout.split() if result.returncode == 0 else None
        if flags is None:
            if os.environ.get("OHIO_GTK_TESTS") == "required":
                self.fail("needs cc and the GLib headers")
            self.skipTest("needs cc and the GLib headers")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        build = pathlib.Path(tmp.name)
        config = build / "config"
        config.mkdir()
        if seen:
            (config / "gnome-initial-setup-done").write_text("yes")
        (build / "function.c").write_text(function)
        (build / "harness.c").write_text(HARNESS)
        subprocess.run(["cc", "-Werror=implicit-function-declaration", "harness.c",
                        "-o", "harness", *flags], cwd=build, check=True, timeout=300)
        return subprocess.run([str(build / "harness"), mode], check=True, timeout=60,
                              capture_output=True, text=True,
                              env={**os.environ, "XDG_CONFIG_HOME": str(config)}).stdout.strip()

    def test_first_login_after_new_account_setup_ends_without_a_second_summary(self):
        self.assertEqual(self.run_check("existing-user", seen=True), "stamps quit finished=1")

    def test_first_login_of_an_account_made_elsewhere_shows_it(self):
        self.assertEqual(self.run_check("existing-user", seen=False), "finished=0")

    def test_new_account_setup_shows_it(self):
        self.assertEqual(self.run_check("new-user", seen=False), "finished=0")
        self.assertEqual(self.run_check("new-user", seen=True), "finished=0")

    def test_the_summary_page_asks_before_it_waits_for_a_click(self):
        self.assertRegex(patch_text(), rf"\+  if \(error == NULL && {FUNCTION} \(page->driver\)\)\n\+    return;")


if __name__ == "__main__":
    unittest.main()
