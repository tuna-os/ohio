#!/usr/bin/env python3
"""Unit tests for ohio/src/luks-unlock.py.

Covers the pure helpers the LUKS install gate relies on: serial-log boot
classification (qemu_check_serial), PPM parsing (read_ppm), watermark
detection (watermark_shown), kernel command line extraction, and the
splash-check / CLI dispatch contract. Nothing here needs QEMU or libvirt.
"""
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPOSITORY = Path(__file__).resolve().parents[1]
MODULE_PATH = REPOSITORY / "ohio" / "src" / "luks-unlock.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("luks_unlock_under_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


luks = _load_module()


def ppm(width, height, pixel_fn, header_extra=b""):
    """Binary P6 PPM; pixel_fn(x, y) -> (r, g, b)."""
    body = bytearray()
    for y in range(height):
        for x in range(width):
            body.extend(bytes(pixel_fn(x, y)))
    return b"P6\n" + header_extra + b"%d %d\n255\n" % (width, height) + bytes(body)


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def write(self, name, data):
        path = self.tmp / name
        if isinstance(data, str):
            path.write_text(data, encoding="utf-8")
        else:
            path.write_bytes(data)
        return str(path)


class QemuCheckSerialTests(TempDirCase):
    def check(self, text):
        return luks.qemu_check_serial(self.write("serial.log", text))

    def test_missing_log_is_empty(self):
        self.assertEqual(luks.qemu_check_serial(str(self.tmp / "absent.log")), "")

    def test_empty_log_is_empty(self):
        self.assertEqual(self.check(""), "")

    def test_emergency_mode(self):
        self.assertEqual(self.check("You are in emergency mode.\n"), "emergency")

    def test_emergency_shell(self):
        self.assertEqual(self.check("Give root password for maintenance (emergency shell)"), "emergency")

    def test_emergency_beats_display_manager(self):
        text = "[  OK  ] Started gdm.service - GNOME Display Manager.\nemergency mode\n"
        self.assertEqual(self.check(text), "emergency")

    def test_gdm_with_ansi_and_line_wrap(self):
        text = "[  \x1b[0;32mOK\x1b[0m  ] Started \n\x1b[0;1;39mgdm.service\x1b[0m\n"
        self.assertEqual(self.check(text), "gdm")

    def test_gdm_by_description(self):
        self.assertEqual(self.check("Started GNOME Display Manager."), "gdm")

    def test_initial_setup_beats_gdm(self):
        text = "Started gnome-initial-setup-first-login.service\nStarted gdm.service\n"
        self.assertEqual(self.check(text), "gnome-initial-setup")

    def test_sddm(self):
        self.assertEqual(self.check("Started sddm.service - Simple Desktop Display Manager."), "sddm")

    def test_login_prompt(self):
        self.assertEqual(self.check("Welcome\nohio login: \n"), "login")

    def test_login_must_end_the_line(self):
        self.assertEqual(self.check("last login: Mon Dec 14 on tty1\n"), "")

    def test_plymouth_prompt(self):
        self.assertEqual(self.check("Please enter passphrase for disk root:"), "plymouth")

    def test_display_manager_beats_plymouth_prompt(self):
        text = "Please enter passphrase for disk root:\nStarted gdm.service\n"
        self.assertEqual(self.check(text), "gdm")

    def test_unrelated_output_is_empty(self):
        self.assertEqual(self.check("[    0.1] Booting the kernel\n"), "")

    def test_invalid_utf8_is_tolerated(self):
        self.assertEqual(self.check(b"\xff\xfe Started gdm.service\n".decode("latin-1")), "gdm")
        path = self.write("raw.log", b"\xff\xfe emergency mode\n")
        self.assertEqual(luks.qemu_check_serial(path), "emergency")


class ReadPpmTests(TempDirCase):
    def test_round_trip(self):
        data = ppm(3, 2, lambda x, y: (x, y, 7))
        got = luks.read_ppm(self.write("a.ppm", data))
        self.assertEqual(got[0:2], (3, 2))
        self.assertEqual(got[2][:3], bytes((0, 0, 7)))
        self.assertEqual(len(got[2]), 3 * 2 * 3)

    def test_comment_in_header_is_skipped(self):
        data = ppm(1, 1, lambda x, y: (9, 8, 7), header_extra=b"# made by qemu\n")
        self.assertEqual(luks.read_ppm(self.write("c.ppm", data)), (1, 1, bytes((9, 8, 7))))

    def test_missing_file(self):
        self.assertIsNone(luks.read_ppm(str(self.tmp / "none.ppm")))

    def test_wrong_magic(self):
        self.assertIsNone(luks.read_ppm(self.write("p3.ppm", b"P3\n1 1\n255\n\x00\x00\x00")))

    def test_wrong_maxval(self):
        self.assertIsNone(luks.read_ppm(self.write("m.ppm", b"P6\n1 1\n65535\n\x00\x00\x00")))

    def test_truncated_pixels(self):
        self.assertIsNone(luks.read_ppm(self.write("t.ppm", b"P6\n2 2\n255\n\x00\x00\x00")))


class WatermarkShownTests(TempDirCase):
    # The reference logo is flattened onto black; the screen is black with the
    # logo drawn where two-step puts it (centred, 96% of the way down).
    SW, SH, MW, MH = 100, 100, 10, 6

    def logo_pixel(self, x, y):
        return (200, 150, 100) if (x + y) % 2 == 0 else (0, 0, 0)

    def mark(self):
        return self.write("mark.ppm", ppm(self.MW, self.MH, self.logo_pixel))

    def screen(self, ox, oy, brightness=1.0):
        def px(x, y):
            lx, ly = x - ox, y - oy
            if 0 <= lx < self.MW and 0 <= ly < self.MH:
                r, g, b = self.logo_pixel(lx, ly)
                return (int(r * brightness), int(g * brightness), int(b * brightness))
            return (0, 0, 0)
        return self.write("screen.ppm", ppm(self.SW, self.SH, px))

    def expected(self):
        return round(0.5 * (self.SW - self.MW)), round(0.96 * (self.SH - self.MH))

    def test_logo_at_expected_position(self):
        ox, oy = self.expected()
        self.assertTrue(luks.watermark_shown(self.screen(ox, oy), self.mark()))

    def test_logo_within_search_window(self):
        ox, oy = self.expected()
        shifted = self.screen(ox + luks.WATERMARK_SEARCH - 1, oy - luks.WATERMARK_SEARCH + 1)
        self.assertTrue(luks.watermark_shown(shifted, self.mark()))

    def test_logo_outside_search_window(self):
        ox, oy = self.expected()
        self.assertFalse(luks.watermark_shown(self.screen(ox - luks.WATERMARK_SEARCH - 8, 10), self.mark()))

    def test_black_screen(self):
        self.assertFalse(luks.watermark_shown(self.screen(-100, -100), self.mark()))

    def test_dim_logo_over_diff_limit(self):
        ox, oy = self.expected()
        self.assertFalse(luks.watermark_shown(self.screen(ox, oy, brightness=0.2), self.mark()))

    def test_missing_screen_or_mark(self):
        ox, oy = self.expected()
        screen, mark = self.screen(ox, oy), self.mark()
        self.assertFalse(luks.watermark_shown(str(self.tmp / "no.ppm"), mark))
        self.assertFalse(luks.watermark_shown(screen, str(self.tmp / "no.ppm")))

    def test_mark_larger_than_screen(self):
        small = self.write("small.ppm", ppm(4, 4, lambda x, y: (0, 0, 0)))
        self.assertFalse(luks.watermark_shown(small, self.mark()))

    def test_all_black_reference_has_no_logo_pixels(self):
        ox, oy = self.expected()
        blank = self.write("blank.ppm", ppm(self.MW, self.MH, lambda x, y: (0, 0, 0)))
        self.assertFalse(luks.watermark_shown(self.screen(ox, oy), blank))


class KernelCmdlineTests(TempDirCase):
    def test_cmdline_stops_at_next_timestamp(self):
        log = "[    0.000000] Kernel command line: root=/dev/mapper/luks quiet splash\n" \
              "[    0.000001] Unknown kernel command line parameters\n"
        self.assertEqual(luks.kernel_cmdline(self.write("s.log", log)), "root=/dev/mapper/luks quiet splash")

    def test_cmdline_at_end_of_log(self):
        log = "[    0.5] Kernel command line: ro splash"
        self.assertEqual(luks.kernel_cmdline(self.write("s.log", log)), "ro splash")

    def test_ansi_is_stripped(self):
        log = "[    0.0] Kernel command line: \x1b[0mro splash\n"
        self.assertEqual(luks.kernel_cmdline(self.write("s.log", log)), "ro splash")

    def test_not_found(self):
        self.assertEqual(luks.kernel_cmdline(self.write("s.log", "nothing here")), "")

    def test_missing_log(self):
        self.assertEqual(luks.kernel_cmdline(str(self.tmp / "none.log")), "")
        self.assertEqual(luks.serial_text(str(self.tmp / "none.log")), "")

    def test_serial_text_collapses_whitespace(self):
        self.assertEqual(luks.serial_text(self.write("s.log", "a\n\n  b\t\x1b[1mc")), "a b c")


class RunSplashCheckTests(TempDirCase):
    def run_check(self, cmdline, watermark_ok):
        log = self.write("s.log", f"[    0.0] Kernel command line: {cmdline}\n")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(luks, "watermark_shown", return_value=watermark_ok), \
                redirect_stdout(out), redirect_stderr(err):
            try:
                luks.run_splash_check("screen.ppm", log, "mark.ppm")
                code = 0
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_pass(self):
        code, out, _ = self.run_check("ro quiet splash", True)
        self.assertEqual(code, 0)
        self.assertIn("OHIO_PLYMOUTH_SPLASH_OK", out)

    def test_missing_splash_karg(self):
        code, out, err = self.run_check("ro quiet", True)
        self.assertEqual(code, 1)
        self.assertIn("OHIO_PLYMOUTH_SPLASH_FAIL failures=1", out)
        self.assertIn("no `splash`", err)

    def test_splash_must_be_a_whole_word(self):
        code, _, _ = self.run_check("ro nosplash splashy", True)
        self.assertEqual(code, 1)

    def test_missing_watermark(self):
        code, out, err = self.run_check("ro splash", False)
        self.assertEqual(code, 1)
        self.assertIn("failures=1", out)
        self.assertIn("watermark", err)

    def test_both_failures_reported(self):
        code, out, _ = self.run_check("ro", False)
        self.assertEqual(code, 1)
        self.assertIn("failures=2", out)


class MainDispatchTests(unittest.TestCase):
    def run_main(self, *argv):
        err = io.StringIO()
        with mock.patch("sys.argv", ["luks-unlock.py", *argv]), redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                luks.main()
        return ctx.exception.code, err.getvalue()

    def test_no_arguments_prints_usage(self):
        code, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("Usage:", err)

    def test_unknown_mode(self):
        code, err = self.run_main("bogus")
        self.assertEqual(code, 1)
        self.assertIn("Unknown mode: 'bogus'", err)

    def test_short_arguments_rejected_for_every_mode(self):
        for mode in ("libvirt", "qemu", "wait-live", "splash-check", "wait-boot"):
            with self.subTest(mode=mode):
                code, err = self.run_main(mode)
                self.assertEqual(code, 1)
                self.assertIn("Usage: luks-unlock.py", err)

    def test_modes_route_to_their_runner(self):
        routes = {
            "libvirt": ("run_libvirt", ["vm", "pw", "mac"]),
            "qemu": ("run_qemu", ["sock", "pw", "log"]),
            "wait-live": ("run_wait_live", ["sock", "shot"]),
            "wait-boot": ("run_wait_boot", ["sock", "shot", "log"]),
            "splash-check": ("run_splash_check", ["shot", "log", "mark"]),
        }
        for mode, (runner, args) in routes.items():
            with self.subTest(mode=mode), mock.patch.object(luks, runner) as run:
                with mock.patch("sys.argv", ["luks-unlock.py", mode, *args]):
                    luks.main()
                run.assert_called_once_with(*args)


if __name__ == "__main__":
    unittest.main()
