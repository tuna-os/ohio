"""desktop-fastfetch-proof.sh opens the Blueshell Flatpak, not a native binary.

ssh is replaced by a fake sshpass on PATH that runs the guest commands here,
against stubs for flatpak, systemctl and systemd-run; the QEMU monitor and
the OCR tools are stubs too, and sleep is instant.
"""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parent
APP = "org.tunaos.blueshell"

STUBS = {
    "sshpass": r'''
case " $* " in *" scp "*) echo "scp" >>"$FAKE_DIR/calls"; exit 0 ;; esac
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break ;; *) shift ;; esac; done
case "$*" in
    "test -e /usr/share/flatpak/preinstall.d/org.tunaos.blueshell.preinstall")
        [ "$FAKE_DECLARED" = 1 ]; exit ;;
esac
exec bash -c "$*"
''',
    # Installed once `flatpak info` was asked FAKE_READY_AFTER times.
    "flatpak": r'''
echo "flatpak $*" >>"$FAKE_DIR/calls"
case "$1" in
    info)
        echo >>"$FAKE_DIR/info"
        [ "$(wc -l <"$FAKE_DIR/info")" -gt "$FAKE_READY_AFTER" ] ;;
    ps) printf '%s\n' "$FAKE_RUNNING" ;;
esac
''',
    "systemctl": r'''
[ "$*" = "--user show-environment" ] && printf '%s\n' WAYLAND_DISPLAY=tuna-nested-1 XDG_CURRENT_DESKTOP=Tuna:GNOME
exit 0
''',
    "systemd-run": 'printf "%s\\n" "$@" >"$FAKE_DIR/launch"\n',
    "socat": r'''
read -r verb path
echo "monitor $verb $path" >>"$FAKE_DIR/calls"
[ "$verb" != screendump ] || : >"$path"
''',
    "convert": 'for out; do :; done; : >"$out"\n',
    # The terminal shows from screendump number FAKE_SHOWN_AT on.
    "tesseract": r'''
if [ "$(grep -c "^monitor screendump" "$FAKE_DIR/calls")" -ge "$FAKE_SHOWN_AT" ]; then
    echo "Linux 7.1 Ohio OHIO-E2E-FASTFETCH"
else
    echo "Display output is not active."
fi
''',
    "sudo": 'exec "$@"\n',
    "journalctl": 'echo "preinstall journal"\n',
    "pgrep": "exit 1\n",
    "sleep": "exit 0\n",
}


class DesktopFastfetchProof(unittest.TestCase):
    def run_proof(self, declared="1", ready_after=0, running=APP, branding=0, shown_at=1):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            bindir = root / "bin"
            bindir.mkdir()
            for name, body in STUBS.items():
                stub = bindir / name
                stub.write_text("#!/usr/bin/bash\n" + body)
                stub.chmod(0o755)
            for name in ("desktop-fastfetch-proof.sh", "fastfetch-ocr-match.sh"):
                shutil.copy(SCRIPTS / name, root / name)
            (root / "branding-proof.sh").write_text(
                f'echo "  FAIL: stub check" >"$5/branding-proof.log"\nexit {branding}\n')
            (root / "monitor").touch()
            env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", FAKE_DIR=d,
                       FAKE_DECLARED=declared, FAKE_READY_AFTER=str(ready_after),
                       FAKE_RUNNING=running, FAKE_SHOWN_AT=str(shown_at))
            result = subprocess.run(
                ["bash", str(root / "desktop-fastfetch-proof.sh"), "22", str(root / "monitor"),
                 "u", "p", str(root / "out.png")],
                capture_output=True, text=True, env=env, timeout=60)
            launch, calls = root / "launch", root / "calls"
            self.launch = launch.read_text().splitlines() if launch.exists() else []
            self.calls = calls.read_text().splitlines() if calls.exists() else []
            return result

    def test_opens_the_flatpak_through_xdg_terminal_exec(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec", self.launch)
        self.assertIn("XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share",
                      self.launch)
        self.assertIn(f"OHIO_TERMINAL_OK terminal={APP}.desktop via=xdg-terminal-exec", r.stdout)
        self.assertNotIn("scp", self.calls)
        # Its window does not stay for the proofs that follow: the Flatpak
        # runs in a scope of its own, which stopping the unit does not reach.
        self.assertIn(f"flatpak kill {APP}", self.calls)

    def test_waits_for_the_first_boot_preinstall_with_the_session_awake(self):
        r = self.run_proof(ready_after=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec", self.launch)
        # One for each wait, and one before the screendump.
        self.assertEqual(self.calls.count("monitor sendkey ctrl"), 4)

    def test_every_screendump_follows_a_key_press_that_keeps_the_display_on(self):
        r = self.run_proof(shown_at=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("read back from the desktop (attempt 3)", r.stdout)
        verbs = [c.split()[1] for c in self.calls if c.startswith("monitor ")]
        self.assertEqual(verbs, ["sendkey", "screendump"] * 3)

    def test_preinstall_that_never_finishes_fails_and_still_takes_the_screenshot(self):
        r = self.run_proof(ready_after=10**6)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"::error::the first-boot preinstall did not install {APP}", r.stdout)
        self.assertIn("preinstall journal", r.stdout)
        self.assertIn("/var/tmp/vte_term.py", self.launch)
        self.assertIn("fastfetch read back from the desktop", r.stdout)
        self.assertNotIn("OHIO_TERMINAL_OK", r.stdout)

    def test_another_terminal_fails(self):
        r = self.run_proof(running="org.gnome.Ptyxis")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec did not open Blueshell", r.stderr)
        self.assertNotIn("OHIO_TERMINAL_OK", r.stdout)

    def test_payload_without_blueshell_falls_back_without_waiting(self):
        r = self.run_proof(declared="0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::the installed payload has no Blueshell", r.stdout)
        self.assertIn("/var/tmp/vte_term.py", self.launch)
        self.assertEqual(self.calls.count("monitor sendkey ctrl"), 1)  # the screendump's

    def test_branding_failure_still_fails_at_the_end(self):
        r = self.run_proof(branding=1)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)
        # The failed checks close the log, where a truncated CI log shows them.
        self.assertIn("FAIL: stub check", r.stderr)


if __name__ == "__main__":
    unittest.main()
