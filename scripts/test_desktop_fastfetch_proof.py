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
import textwrap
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
    "convert": 'for out; do :; done\n[ "$out" = info: ] && { echo 0.0012; exit; }\n: >"$out"\n',
    # The terminal shows from screendump number FAKE_SHOWN_AT on.
    # FAKE_DISPLAY=idle: off unless a key came right before the screendump;
    # FAKE_DISPLAY=off: no key brings it back.
    "tesseract": r'''
lit=1
case "$FAKE_DISPLAY" in
    idle) tail -n 2 "$FAKE_DIR/calls" | grep -qx "monitor sendkey ctrl" || lit=0 ;;
    off) lit=0 ;;
esac
[ "$(grep -c "^monitor screendump" "$FAKE_DIR/calls")" -ge "$FAKE_SHOWN_AT" ] || lit=0
# FAKE_KEYRING=1: the keyring prompt covers the desktop until Escape.
if [ "${FAKE_KEYRING:-0}" = 1 ] && ! grep -qx "monitor sendkey esc" "$FAKE_DIR/calls"; then
    printf '%s\n' "An application wants access to the keyring \"Login\", but it" "is locked" "Cancel Unlock"
    exit 0
fi
[ "$lit" = 1 ] && echo "Linux 7.1 Ohio OHIO-E2E-FASTFETCH" || echo "Display output is not active."
''',
    "loginctl": 'echo "LockedHint=no"\n',
    "coredumpctl": 'echo "no coredumps"\n',
    "sudo": '[ "$1" != -n ] || shift\nexec "$@"\n',
    "journalctl": 'echo "preinstall journal"\n',
    "pgrep": "exit 1\n",
    "sleep": "exit 0\n",
}


class DesktopFastfetchProof(unittest.TestCase):
    def run_proof(self, declared="1", ready_after=0, running=APP, branding=0,
                  display="on", shown_at=1, keyring="0"):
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
                       FAKE_RUNNING=running, FAKE_DISPLAY=display, FAKE_SHOWN_AT=str(shown_at),
                       FAKE_KEYRING=keyring)
            result = subprocess.run(
                ["bash", str(root / "desktop-fastfetch-proof.sh"), "22", str(root / "monitor"),
                 "u", "p", str(root / "out.png")],
                capture_output=True, text=True, env=env, timeout=60)
            launch, calls = root / "launch", root / "calls"
            state = root / "desktop-proof-failure.log"
            self.state = state.read_text() if state.exists() else None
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
        self.assertIsNone(self.state)
        # Its window does not stay for the proofs that follow: the Flatpak
        # runs in a scope of its own, which stopping the unit does not reach.
        self.assertIn(f"flatpak kill {APP}", self.calls)

    def test_waits_for_the_first_boot_preinstall_with_the_session_awake(self):
        r = self.run_proof(ready_after=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec", self.launch)
        launched = self.calls.index("flatpak ps --columns=application")
        self.assertGreaterEqual(self.calls[:launched].count("monitor sendkey ctrl"), 3)

    def test_every_screendump_follows_a_key_press_that_keeps_the_display_on(self):
        r = self.run_proof(shown_at=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("read back from the desktop (attempt 3)", r.stdout)
        verbs = [c.split()[1] for c in self.calls if c.startswith("monitor ")]
        dumps = [i for i, v in enumerate(verbs) if v == "screendump"]
        self.assertEqual(len(dumps), 3)
        self.assertEqual([verbs[i - 1] for i in dumps], ["sendkey"] * 3)

    def test_wakes_an_idle_display_before_each_screendump(self):
        r = self.run_proof(display="idle")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("fastfetch read back from the desktop (attempt 1)", r.stdout)

    def test_cancels_the_keyring_prompt_that_covers_the_terminal(self):
        r = self.run_proof(keyring="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("cancelling the keyring prompt", r.stdout)
        self.assertEqual(self.calls.count("monitor sendkey esc"), 1)

    def test_sends_no_escape_without_a_keyring_prompt(self):
        r = self.run_proof(shown_at=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("monitor sendkey esc", self.calls)

    def test_display_that_stays_off_fails_with_the_session_state(self):
        r = self.run_proof(display="off")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("fastfetch output was not visible", r.stderr)
        self.assertIn("LockedHint=no", r.stderr)
        self.assertIn("no coredumps", r.stderr)
        # Kept beside the screenshot, for the workflow to publish.
        self.assertIn("no coredumps", self.state)
        # A CI log is read from its end: what tells a locked, blank or dead
        # screen apart comes after the journal and the transcript.
        tail = r.stderr.split("last OCR transcript:")[1]
        self.assertIn("LockedHint=no", tail)
        self.assertIn("screenshot mean brightness (0 is black): 0.0012", tail)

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
        self.assertFalse([c for c in self.calls if c.startswith("flatpak info")])

    def test_branding_failure_still_fails_at_the_end(self):
        r = self.run_proof(branding=1)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)
        # The failed checks close the log, where a truncated CI log shows them.
        self.assertIn("FAIL: stub check", r.stderr)


class PublishFailedProof(unittest.TestCase):
    """The workflow's screenshot step, run with gh and convert stubbed."""

    def published(self, failed):
        workflow = (SCRIPTS.parent / ".github/workflows/test-plain-install.yml").read_text()
        step = workflow.split("- name: Convert and publish screenshot\n")[1].split("\n      - name:")[0]
        script = textwrap.dedent(step.split("        run: |\n")[1])
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "output").mkdir()
            (root / "output/desktop-fastfetch.png").write_text("png")
            if failed:
                (root / "output/desktop-proof-failure.log").write_text("LockedHint=yes")
            for name, body in {
                "gh": 'case "$*" in *PUT*) echo "$4" >>puts; cat >/dev/null ;; *) exit 1 ;; esac\n',
                "convert": 'echo boot >"$2"\n',
                "sudo": "exit 0\n",
            }.items():
                (root / name).write_text("#!/usr/bin/bash\n" + body)
                (root / name).chmod(0o755)
            # The boot screenshot's fixed /tmp paths move into the sandbox.
            script = script.replace("/tmp/plain-", f"{d}/plain-")
            env = dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", REPO="o/r", RUN_ID="7",
                       INSTALLER_CHANNEL="stable", VARIANT_SUFFIX="", GITHUB_OUTPUT=f"{d}/out")
            subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=d, env=env,
                           check=True, capture_output=True, timeout=60)
            return [p.rsplit("/", 1)[1] for p in (root / "puts").read_text().split()]

    def test_a_failed_proof_publishes_its_screenshot_and_session_state(self):
        self.assertEqual(self.published(failed=True),
                         ["final-boot.png", "desktop-fastfetch.png", "desktop-proof-failure.log"])

    def test_a_passing_proof_publishes_the_boot_screenshot_only(self):
        self.assertEqual(self.published(failed=False), ["final-boot.png"])


if __name__ == "__main__":
    unittest.main()
