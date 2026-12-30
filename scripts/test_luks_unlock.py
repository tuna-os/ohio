"""ohio/src/luks-unlock.py: the pure checks behind the LUKS install gate.

Serial-log classification, the Plymouth watermark proof, the `splash` kernel
argument check and the command line. Nothing here needs QEMU or libvirt; the
modes that drive a VM are replaced by mocks.
"""
import contextlib
import importlib.util
import io
import itertools
import os
import pathlib
import tempfile
import unittest
import warnings
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "ohio/src/luks-unlock.py"
spec = importlib.util.spec_from_file_location("luks_unlock", SCRIPT)
luks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(luks)

EMERGENCY = "You are in emergency mode. After logging in, type journalctl -xb.\n"
SETUP = "[  OK  ] Started gnome-initial-setup.service - GNOME Initial Setup.\n"
GDM = "[  OK  ] Started gdm.service - GNOME Display Manager.\n"
SDDM = "[  OK  ] Started sddm.service - Simple Desktop Display Manager.\n"
LOGIN = "\nohio login: \n"
PLYMOUTH = "Please enter passphrase for disk QEMU_HARDDISK (luks-root)::\n"

# Two-step centres the watermark and puts it 96% of the way down.
SCREEN_W, SCREEN_H = 100, 100
MARK_W, MARK_H = 10, 6
MARK_X, MARK_Y = 45, 90


def ppm(width, height, pixels, header=None):
    return (header or b"P6\n%d %d\n255\n" % (width, height)) + bytes(pixels)


def mark_pixels():
    """A bright bar with a black border, as the flattened logo has."""
    pixels = bytearray(MARK_W * MARK_H * 3)
    for y in range(1, MARK_H - 1):
        for x in range(1, MARK_W - 1):
            i = (y * MARK_W + x) * 3
            pixels[i:i + 3] = bytes((200, 40, 20 * x))
    return pixels


def screen_pixels(left, top, dim=0):
    """A black screen with the watermark drawn at (left, top)."""
    mark = mark_pixels()
    screen = bytearray(SCREEN_W * SCREEN_H * 3)
    for y in range(MARK_H):
        row = bytes(max(0, value - dim) for value in mark[y * MARK_W * 3:(y + 1) * MARK_W * 3])
        i = ((top + y) * SCREEN_W + left) * 3
        screen[i:i + len(row)] = row
    return screen


class TempFiles(unittest.TestCase):
    def setUp(self):
        # The one-shot script leaves closing its files to the interpreter.
        self.enterContext(warnings.catch_warnings())
        warnings.simplefilter("ignore", ResourceWarning)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.missing = str(self.tmp / "missing")

    def write(self, name, data):
        path = self.tmp / name
        path.write_bytes(data.encode() if isinstance(data, str) else bytes(data))
        return str(path)


class CheckSerial(TempFiles):
    def check(self, text):
        return luks.qemu_check_serial(self.write("serial.log", text))

    def test_each_marker(self):
        cases = {
            EMERGENCY: "emergency",
            "Entering emergency shell\n": "emergency",
            SETUP: "gnome-initial-setup",
            GDM: "gdm",
            "[  OK  ] Started GNOME Display Manager.\n": "gdm",
            SDDM: "sddm",
            "[  OK  ] Started Simple Desktop Display Manager.\n": "sddm",
            LOGIN: "login",
            PLYMOUTH: "plymouth",
        }
        for text, state in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.check(text), state)

    def test_emergency_wins_wherever_it_appears(self):
        for other in (SETUP, GDM, SDDM, LOGIN, PLYMOUTH):
            with self.subTest(other=other):
                self.assertEqual(self.check(EMERGENCY + other), "emergency")
                self.assertEqual(self.check(other + EMERGENCY), "emergency")

    def test_boot_markers_outrank_the_ones_before_them(self):
        # The passphrase prompt stays in the log after the disk is unlocked.
        ranked = [(SETUP, "gnome-initial-setup"), (GDM, "gdm"), (SDDM, "sddm"),
                  (LOGIN, "login"), (PLYMOUTH, "plymouth")]
        for i, (text, state) in enumerate(ranked):
            for lower, _ in ranked[i + 1:]:
                with self.subTest(state=state, lower=lower):
                    self.assertEqual(self.check(lower + text), state)
                    self.assertEqual(self.check(text + lower), state)

    def test_ansi_codes_and_line_breaks_inside_a_unit_message(self):
        self.assertEqual(
            self.check("[\x1b[0;32m  OK  \x1b[0m] Started \r\n\x1b[0;1;39mgdm.service\r\n\x1b[0m - GNOME"),
            "gdm")

    def test_text_that_proves_nothing(self):
        for text in ("", "Starting gdm.service - GNOME Display Manager...\n",
                     "Failed to start gdm.service\n",
                     "ohio login: tester\n", "systemd-logind: New login: seat0\n"):
            with self.subTest(text=text):
                self.assertEqual(self.check(text), "")

    def test_missing_log(self):
        self.assertEqual(luks.qemu_check_serial(self.missing), "")

    def test_initial_setup_proof_markers_are_boot_markers(self):
        # A real proof boot: GDM's "Started" line never reaches the serial log.
        starting = "         Starting gdm.service - GNOME Display Manager...\n"
        for marker in ("OHIO_INITIAL_SETUP_OK", "OHIO_INITIAL_SETUP_FAIL"):
            with self.subTest(marker=marker):
                state = self.check(f"{starting}{marker}\r\n")
                self.assertEqual(state, "initial-setup-proof")
                with mock.patch.object(luks, "run_wait_live") as wait_live, \
                        contextlib.redirect_stdout(io.StringIO()):
                    luks.run_wait_boot(self.missing, self.missing, self.write("serial.log", marker))
                wait_live.assert_called_once()
        self.assertEqual(self.check(EMERGENCY + "OHIO_INITIAL_SETUP_OK\n"), "emergency")

    def test_invalid_utf8(self):
        self.assertEqual(self.check(b"\xff\xfe garbage\n" + GDM.encode()), "gdm")


class ReadPpm(TempFiles):
    def read(self, data):
        return luks.read_ppm(self.write("image.ppm", data))

    def test_pixels(self):
        # The first pixel bytes are whitespace, which the header must not eat.
        pixels = b"\n \t" + bytes(range(3))
        self.assertEqual(self.read(ppm(2, 1, pixels)), (2, 1, pixels))

    def test_comments_and_loose_whitespace_in_the_header(self):
        header = b"P6\n# made by ImageMagick\n2   1\n# depth\n255\n"
        self.assertEqual(self.read(ppm(2, 1, b"abcdef", header)), (2, 1, b"abcdef"))

    def test_rejects(self):
        cases = {
            "empty": b"",
            "header only": b"P6\n2 1",
            "ascii format": ppm(1, 1, b"abc", b"P3\n1 1\n255\n"),
            "16-bit": ppm(1, 1, b"abcdef", b"P6\n1 1\n65535\n"),
            "truncated pixels": ppm(2, 1, b"abcde"),
        }
        for name, data in cases.items():
            with self.subTest(name):
                self.assertIsNone(self.read(data))

    def test_missing_file(self):
        self.assertIsNone(luks.read_ppm(self.missing))


class WatermarkShown(TempFiles):
    def setUp(self):
        super().setUp()
        self.mark = self.write("mark.ppm", ppm(MARK_W, MARK_H, mark_pixels()))

    def shown(self, pixels):
        return luks.watermark_shown(self.write("screen.ppm", ppm(SCREEN_W, SCREEN_H, pixels)), self.mark)

    def test_at_the_expected_position(self):
        self.assertTrue(self.shown(screen_pixels(MARK_X, MARK_Y)))

    def test_small_offset_and_colour_drift(self):
        reach = luks.WATERMARK_SEARCH
        self.assertTrue(self.shown(screen_pixels(MARK_X - reach, MARK_Y - reach)))
        self.assertTrue(self.shown(screen_pixels(MARK_X, MARK_Y, dim=luks.WATERMARK_MAX_DIFF // 2)))

    def test_elsewhere_on_the_screen(self):
        reach = luks.WATERMARK_SEARCH
        self.assertFalse(self.shown(screen_pixels(MARK_X, 10)))
        self.assertFalse(self.shown(screen_pixels(MARK_X - reach - MARK_W, MARK_Y)))

    def test_plain_screens(self):
        size = SCREEN_W * SCREEN_H * 3
        self.assertFalse(self.shown(bytes(size)))
        self.assertFalse(self.shown(b"\xff" * size))

    def test_unusable_images(self):
        screen = self.write("screen.ppm", ppm(SCREEN_W, SCREEN_H, screen_pixels(MARK_X, MARK_Y)))
        black = self.write("black.ppm", ppm(MARK_W, MARK_H, bytes(MARK_W * MARK_H * 3)))
        self.assertFalse(luks.watermark_shown(self.missing, self.mark))
        self.assertFalse(luks.watermark_shown(screen, self.missing))
        # A watermark with no logo in it would match any screen.
        self.assertFalse(luks.watermark_shown(screen, black))
        # A screen smaller than the watermark.
        self.assertFalse(luks.watermark_shown(self.mark, screen))


class KernelCmdline(TempFiles):
    def cmdline(self, text):
        return luks.kernel_cmdline(self.write("serial.log", text))

    def test_serial_text_strips_ansi_and_collapses_whitespace(self):
        path = self.write("serial.log", b"\x1b[0;32m  OK\x1b[0m \r\n\tdone \xff\n")
        self.assertEqual(luks.serial_text(path), "OK done \ufffd")
        self.assertEqual(luks.serial_text(self.missing), "")

    def test_stops_at_the_next_kernel_message(self):
        self.assertEqual(
            self.cmdline("[    0.000000] Kernel command line: root=UUID=1 splash quiet\r\n"
                         "[    0.012345] Unknown kernel command line parameters\r\n"),
            "root=UUID=1 splash quiet")

    def test_last_line_of_the_log(self):
        self.assertEqual(self.cmdline("Kernel command line: quiet splash\n"), "quiet splash")

    def test_not_found(self):
        self.assertEqual(self.cmdline("[    0.000000] Linux version 7\n"), "")
        self.assertEqual(luks.kernel_cmdline(self.missing), "")


class SplashCheck(TempFiles):
    def run_check(self, args, top=MARK_Y):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                luks.run_splash_check(
                    self.write("screen.ppm", ppm(SCREEN_W, SCREEN_H, screen_pixels(MARK_X, top))),
                    self.write("serial.log", f"[    0.000000] Kernel command line: {args}\n"
                                             "[    0.010000] splash\n"),
                    self.write("mark.ppm", ppm(MARK_W, MARK_H, mark_pixels())))
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_pass(self):
        code, out, err = self.run_check("quiet splash")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("OHIO_PLYMOUTH_SPLASH_OK", out)

    def test_splash_must_be_its_own_argument(self):
        for args in ("quiet", "quiet nosplash", "quiet splash=0"):
            with self.subTest(args=args):
                code, out, err = self.run_check(args)
                self.assertEqual(code, 1)
                self.assertIn("OHIO_PLYMOUTH_SPLASH_FAIL failures=1", out)
                self.assertNotIn("OHIO_PLYMOUTH_SPLASH_OK", out)
                self.assertIn("no `splash`", err)

    def test_any_reference_in_the_list_will_do(self):
        screen = self.write("screen.ppm", ppm(SCREEN_W, SCREEN_H, screen_pixels(MARK_X, MARK_Y)))
        mark = self.write("mark.ppm", ppm(MARK_W, MARK_H, mark_pixels()))
        self.assertTrue(luks.any_watermark_shown(screen, os.pathsep.join([self.missing, mark])))
        self.assertFalse(luks.any_watermark_shown(screen, self.missing))

    def test_watermark_missing(self):
        code, out, err = self.run_check("quiet splash", top=10)
        self.assertEqual(code, 1)
        self.assertIn("OHIO_PLYMOUTH_SPLASH_FAIL failures=1", out)
        self.assertIn("watermark", err)

    def test_reports_both_failures(self):
        code, out, _ = self.run_check("quiet", top=10)
        self.assertEqual(code, 1)
        self.assertIn("failures=2", out)


class PromptWait(TempFiles):
    """A person may be slow: the prompt must still be there afterwards (#491)."""

    def answer(self, env, serial_after_wait=PLYMOUTH):
        """Run qemu mode up to the passphrase. Return (exit code, events)."""
        serial = self.write("serial.log", PLYMOUTH)
        events, clock = [], [0.0]

        def sleep(seconds):
            clock[0] += seconds
            if clock[0] > 90:
                pathlib.Path(serial).write_text(serial_after_wait)

        code = 0
        with mock.patch.dict(luks.os.environ, env, clear=True), \
                mock.patch.object(luks.time, "time", lambda: clock[0]), \
                mock.patch.object(luks.time, "sleep", sleep), \
                mock.patch.object(luks, "qemu_screendump", return_value=(0.0, "0" * 32)), \
                mock.patch.object(luks, "qemu_send_passphrase",
                                  side_effect=lambda *a: events.append(("send", clock[0]))), \
                mock.patch.object(luks, "run_wait_boot"), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                luks.run_qemu(self.missing, "secret", serial)
            except SystemExit as exit_:
                code = exit_.code
        return code, events

    def test_no_wait_by_default(self):
        code, events = self.answer({})
        self.assertEqual(code, 0)
        self.assertEqual(events, [("send", luks.PLYMOUTH_WAIT)])

    def test_passphrase_is_sent_after_the_wait(self):
        code, events = self.answer({"LUKS_PROMPT_WAIT": "120"})
        self.assertEqual(code, 0)
        self.assertEqual(events, [("send", luks.PLYMOUTH_WAIT + 120)])

    def test_emergency_mode_during_the_wait_fails_without_typing(self):
        code, events = self.answer({"LUKS_PROMPT_WAIT": "120"}, PLYMOUTH + EMERGENCY)
        self.assertEqual((code, events), (2, []))


class AnimatedSplash(TempFiles):
    """Ohio's own theme never stops moving, so no two frames are identical."""

    def run_qemu(self, box):
        """Animated frames with the name, and the passphrase box if `box`."""
        entry_w, entry_h = 20, 8
        entry = self.write("entry.ppm", ppm(entry_w, entry_h, b"\xf4" * (entry_w * entry_h * 3)))
        mark = self.write("mark.ppm", ppm(MARK_W, MARK_H, mark_pixels()))
        # ohio.script: the lock and the box are one row, centred on the screen.
        left = (SCREEN_W - luks.LOCK_WIDTH - entry_w) // 2 + luks.LOCK_WIDTH
        top = (SCREEN_H - entry_h) // 2
        serial = self.write("serial.log", "no cryptsetup status line\n")
        frames, sent, clock = itertools.count(), [], [0.0]

        def screendump(sock, path):
            screen = screen_pixels(MARK_X, MARK_Y)
            screen[next(frames) % 300] = 255  # a firefly
            if box:
                for y in range(top, top + entry_h):
                    i = (y * SCREEN_W + left) * 3
                    screen[i:i + entry_w * 3] = b"\xf4" * (entry_w * 3)
            pathlib.Path(path).write_bytes(ppm(SCREEN_W, SCREEN_H, screen))
            return 19.5, str(bytes(screen).__hash__())

        def sleep(seconds):
            clock[0] += seconds

        env = {"OHIO_PLYMOUTH_WATERMARK": mark, "OHIO_PLYMOUTH_ENTRY": entry}
        code = 0
        with mock.patch.dict(luks.os.environ, env, clear=True), \
                mock.patch.object(luks.time, "time", lambda: clock[0]), \
                mock.patch.object(luks.time, "sleep", sleep), \
                mock.patch.object(luks, "qemu_screendump", screendump), \
                mock.patch.object(luks, "qemu_send_passphrase",
                                  side_effect=lambda *a: sent.append(clock[0])), \
                mock.patch.object(luks, "run_wait_boot"), \
                mock.patch("shutil.copy2"), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                luks.run_qemu(self.missing, "secret", serial)
            except SystemExit as exit_:
                code = exit_.code
        return code, len(sent)

    def test_the_passphrase_box_is_the_prompt(self):
        self.assertEqual(self.run_qemu(box=True), (0, 1))

    def test_the_splash_without_the_box_is_not_a_prompt(self):
        self.assertEqual(self.run_qemu(box=False), (1, 0))

    def test_the_recipe_passes_the_box(self):
        recipe = (SCRIPT.parents[2] / "iso.justfile").read_text(encoding="utf-8")
        self.assertIn("files/plymouth/ohio/entry.png", recipe)
        self.assertIn('OHIO_PLYMOUTH_ENTRY="$ENTRY"', recipe)


class InitialSetupBootWait(TempFiles):
    """GNOME Initial Setup's welcome page redraws every 5 s (#489)."""

    def wait(self, serial, frame):
        """run_wait_boot on a fake clock; frame(seconds) is (brightness, hash)."""
        log = self.write("serial.log", serial.encode())
        now = [0.0]

        def screendump(sock, path):
            now[0] += 0.5
            return frame(now[0])

        def sleep(seconds):
            now[0] += seconds

        with mock.patch.object(luks, "qemu_screendump", screendump), \
                mock.patch.object(luks.time, "time", lambda: now[0]), \
                mock.patch.object(luks.time, "sleep", sleep), \
                mock.patch("shutil.copy2"), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            luks.run_wait_boot("monitor.sock", "shot.ppm", log)
        return now[0]

    @staticmethod
    def welcome(seconds):
        return 200.0, f"language-{int(seconds // 5)}"

    def test_a_cycling_welcome_page_is_a_booted_system(self):
        self.assertLess(self.wait("OHIO_INITIAL_SETUP_OK\n", self.welcome), 30)

    def test_initial_setup_still_has_to_stay_bright(self):
        def flashing(seconds):
            return (200.0, "frame") if seconds % 8 < 4 else (0.13, "off")

        with self.assertRaises(SystemExit):
            self.wait("OHIO_INITIAL_SETUP_OK\n", flashing)

    def test_other_boots_still_need_identical_frames(self):
        with self.assertRaises(SystemExit):
            self.wait("Started gdm.service\n", self.welcome)


class Main(unittest.TestCase):
    # mode: (function it calls, number of arguments)
    MODES = {
        "libvirt": ("run_libvirt", 3),
        "qemu": ("run_qemu", 3),
        "wait-live": ("run_wait_live", 2),
        "wait-boot": ("run_wait_boot", 3),
        "splash-check": ("run_splash_check", 3),
    }

    def run_main(self, *args):
        """Return (exit code, stderr, calls), with every mode mocked."""
        err, calls, code = io.StringIO(), [], 0
        with contextlib.ExitStack() as stack:
            for name, _ in self.MODES.values():
                stack.enter_context(mock.patch.object(
                    luks, name, side_effect=lambda *a, name=name: calls.append((name, *a))))
            stack.enter_context(mock.patch.object(luks.sys, "argv", ["luks-unlock.py", *args]))
            stack.enter_context(contextlib.redirect_stderr(err))
            try:
                luks.main()
            except SystemExit as exit_:
                code = exit_.code
        return code, err.getvalue(), calls

    def test_dispatch(self):
        for mode, (name, count) in self.MODES.items():
            with self.subTest(mode=mode):
                args = ["one", "two", "three"][:count]
                self.assertEqual(self.run_main(mode, *args), (0, "", [(name, *args)]))

    def test_missing_arguments(self):
        for mode, (_, count) in self.MODES.items():
            with self.subTest(mode=mode):
                code, err, calls = self.run_main(mode, *["x"] * (count - 1))
                self.assertEqual((code, calls), (1, []))
                self.assertIn(f"Usage: luks-unlock.py {mode} ", err)

    def test_no_mode(self):
        code, err, calls = self.run_main()
        self.assertEqual((code, calls), (1, []))
        self.assertIn("Usage:", err)

    def test_unknown_mode(self):
        code, err, calls = self.run_main("bogus", "one", "two", "three")
        self.assertEqual((code, calls), (1, []))
        self.assertIn("Unknown mode: 'bogus'", err)
        for mode in self.MODES:
            self.assertIn(repr(mode), err)


class WaitLive(TempFiles):
    SNAP = pathlib.Path("/tmp/luks-live-boot-snap.ppm")

    def setUp(self):
        super().setUp()
        self.addCleanup(lambda: self.SNAP.unlink(missing_ok=True))

    def _run(self, frames):
        out_ppm = self.tmp / "out.ppm"
        it = iter(frames)

        def fake_screendump(_sock, path):
            data, brightness, md5 = next(it)
            if data is not None:
                pathlib.Path(path).write_bytes(data)
            return brightness, md5

        times = itertools.chain([0.0] + [float(i + 1) for i in range(len(frames))],
                                itertools.repeat(301.0))
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with (mock.patch.object(luks, "qemu_screendump", side_effect=fake_screendump),
              mock.patch.object(luks.time, "time", side_effect=times),
              mock.patch.object(luks.time, "sleep"),
              contextlib.redirect_stdout(out),
              contextlib.redirect_stderr(err)):
            try:
                luks.run_wait_live("/tmp/nonexistent.sock", str(out_ppm))
            except SystemExit as exit_:
                code = exit_.code
        return code, out_ppm, err.getvalue()

    def test_dark_frame_preserved_on_timeout(self):
        dark = ppm(2, 2, bytes(12))
        code, out_ppm, err = self._run([(dark, 0.13, "a1b2c3d4"), (dark, 0.13, "a1b2c3d4")])
        self.assertEqual(code, 1)
        self.assertTrue(out_ppm.is_file(), "dark frame should be preserved on timeout")
        self.assertEqual(out_ppm.read_bytes(), dark)
        self.assertIn("never reached brightness threshold", err)

    def test_bright_stable_frame_succeeds(self):
        bright = ppm(2, 2, b"\x80" * 12)
        frames = [(bright, 10.0, "cafebabe")] * 4
        code, out_ppm, _ = self._run(frames)
        self.assertEqual(code, 0)
        self.assertEqual(out_ppm.read_bytes(), bright)

    def test_failed_screendump_leaves_no_screenshot(self):
        code, out_ppm, _ = self._run([(None, -1, ""), (None, -1, "")])
        self.assertEqual(code, 1)
        self.assertFalse(out_ppm.exists())


if __name__ == "__main__":
    unittest.main()
