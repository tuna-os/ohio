"""password-login-proof.sh: its login driving, its checks, and its CI wiring.

A fake sshpass runs each guest command locally, with systemctl, loginctl and
the rest stubbed; a fake socat records what reaches the QEMU monitor. The fake
greeter opens a session once the password and Return arrive, and the fake
session manager's Logout closes it again.
"""
import os
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = pathlib.Path(__file__).with_name("password-login-proof.sh")
WORKFLOW = ROOT / ".github/workflows/test-plain-install.yml"
PASSWORD = "ohio7est"

CUSTOM_CONF = "[daemon]\nAutomaticLoginEnable=True\nAutomaticLogin=tester\nFallbackSession=tuna\n"

STUBS = {
    # Runs the guest command here, against the fake /etc/gdm and boot_id.
    "sshpass": r'''
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break;; *) shift;; esac; done
cmd="$*"
cmd=${cmd//\/etc\/gdm/$FAKE}
cmd=${cmd//\/proc\/sys\/kernel\/random/$FAKE}
exec bash -c "$cmd"
''',
    "sudo": '[ "$1" = -n ] && shift\nexec "$@"\n',
    "sleep": "exit 0\n",
    "timeout": 'shift; exec "$@"\n',
    "convert": 'cp "$1" "$2"\n',
    "socat": r'''
while read -r line; do
    echo "$line" >> "$FAKE/monitor.log"
    case "$line" in
        "screendump "*) echo P6 > "${line#screendump }" ;;
        "sendkey ret")
            echo x >> "$FAKE/returns"
            [ "$(wc -l < "$FAKE/returns")" -ge "${FAKE_LOGIN_AFTER:-2}" ] && : > "$FAKE/loggedin" ;;
    esac
done
exit 0
''',
    "loginctl": r'''
case "$1" in
    list-sessions)
        [ -e "$FAKE/loggedout" ] && [ "${FAKE_NO_SESSIONS:-0}" = 1 ] && exit 1
        echo "3 1000 tester - - no"
        if [ -e "$FAKE/loggedout" ]; then
            [ "${FAKE_NO_GREETER:-0}" = 1 ] || echo "c1 60578 gdm-greeter seat0 tty1 no"
            [ "${FAKE_SESSION_STAYS:-0}" = 0 ] || echo "5 1000 tester seat0 tty2 no"
            exit 0
        fi
        [ -e "$FAKE/loggedin" ] || echo "c1 60578 gdm-greeter seat0 tty1 no"
        if [ -e "$FAKE/loggedin" ] || [ "${FAKE_AUTOLOGIN:-0}" = 1 ]; then echo "4 1000 tester seat0 tty2 no"; fi ;;
    show-session)
        case "$2" in
            3) printf 'Name=tester\nService=sshd\nType=tty\nClass=user\nState=active\n' ;;
            c1) printf 'Name=gdm-greeter\nService=gdm-launch-environment\nType=wayland\nClass=greeter\nState=active\n' ;;
            4) printf 'Name=tester\nService=gdm-password\nType=wayland\nClass=user\nState=active\n' ;;
            5) printf 'Name=tester\nService=gdm-password\nType=wayland\nClass=user\nState=closing\n' ;;
        esac ;;
esac
''',
    "pgrep": r'''
case "$*" in
    *tuna-greeter*) [ ! -e "$FAKE/loggedout" ] || [ "${FAKE_NO_GREETER_PROCESS:-0}" = 0 ] ;;
    *plymouthd*) [ "${FAKE_STUCK:-0}" = 1 ] && echo 321 ;;
    *) exit 1 ;;
esac
''',
    "systemctl": r'''
stuck=${FAKE_STUCK:-0}
case "$1" in
    reboot) echo new-boot > "$FAKE/boot_id"; exit 255 ;;
    list-jobs) [ "$stuck" = 0 ] || echo "493 plymouth-quit-wait.service start running" ;;
    is-active)
        if [ "$stuck" = 0 ]; then echo active
        elif [ "$2" = plymouth-quit-wait.service ]; then echo activating
        else echo inactive; fi ;;
    is-system-running) [ "$stuck" = 0 ] && echo running || echo starting ;;
esac
''',
    "gdbus": r'''
case "$*" in
    *SessionManager*)
        echo "$DBUS_SESSION_BUS_ADDRESS $*" >> "$FAKE/logout.log"
        [ "${FAKE_LOGOUT_REFUSED:-0}" = 0 ] || { echo "Error: Logout has been locked down" >&2; exit 1; }
        : > "$FAKE/loggedout" ;;
    *) [ "${FAKE_STUCK:-0}" = 0 ] ;;
esac
''',
    "journalctl": r'''
if [ -e "$FAKE/loggedout" ]; then
    [ "${FAKE_NO_JOURNAL:-0}" = 0 ] || exit 1
    [ -z "${FAKE_GDM_ERROR:-}" ] || echo "Gdm: $FAKE_GDM_ERROR"
fi
echo "an ordinary line"
[ "${FAKE_PP_TIMEOUT:-0}" = 0 ] || echo "Failed to activate service 'org.freedesktop.UPower.PowerProfiles': timed out (service_start_timeout=25000ms)"
''',
}


class PasswordLoginProof(unittest.TestCase):
    def run_proof(self, password=PASSWORD, **fake):
        with tempfile.TemporaryDirectory() as d:
            tmp = pathlib.Path(d)
            bindir = tmp / "bin"
            bindir.mkdir()
            for name, body in STUBS.items():
                path = bindir / name
                path.write_text("#!/usr/bin/env bash\n" + body)
                path.chmod(0o755)
            (tmp / "boot_id").write_text("old-boot\n")
            (tmp / "custom.conf").write_text(CUSTOM_CONF)
            (tmp / "monitor.sock").touch()
            env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", FAKE=str(tmp), **fake)
            out = tmp / "out"
            r = subprocess.run(
                ["bash", str(SCRIPT), "22", str(tmp / "monitor.sock"), "tester", password, str(out)],
                capture_output=True, text=True, env=env, timeout=120)
            log = tmp / "monitor.log"
            self.monitor = log.read_text().splitlines() if log.exists() else []
            logout = tmp / "logout.log"
            self.logout = logout.read_text().splitlines() if logout.exists() else []
            self.conf = (tmp / "custom.conf").read_text()
            self.files = {p.name for p in out.iterdir()} if out.exists() else set()
            proof_log = out / "password-login-proof.log"
            self.log = proof_log.read_text() if proof_log.exists() else ""
            return r

    def keys(self):
        return [line.split()[1] for line in self.monitor if line.startswith("sendkey ")]

    def annotation(self, r):
        """The one GitHub annotation the run printed."""
        lines = [line for line in (r.stdout + r.stderr).splitlines() if line.startswith("::")]
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def test_password_login_passes(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.annotation(r),
                         "::notice::password login proof passed: Plymouth released, "
                         "boot targets reached, Power Profiles answered, "
                         "logout returned to the greeter")
        self.assertIn("OHIO_PASSWORD_LOGIN_PROOF_PASS", r.stdout)
        self.assertIn("0 failure(s)", self.log)
        self.assertNotIn("FAIL", self.log)
        self.assertEqual(self.keys(), ["ret", *PASSWORD, "ret"])
        self.assertEqual(self.conf, "[daemon]\nFallbackSession=tuna\n")
        self.assertLessEqual({"greeter.png", "session.png", "logout-greeter.png"}, self.files)
        self.assertNotIn(PASSWORD, r.stdout + r.stderr + self.log)

    def test_retries_the_typing_once(self):
        r = self.run_proof(FAKE_LOGIN_AFTER="4")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        attempt = ["ret", *PASSWORD, "ret"]
        self.assertEqual(self.keys(), [*attempt, "esc", *attempt])

    def test_login_that_never_happens_is_its_own_failure(self):
        r = self.run_proof(FAKE_LOGIN_AFTER="99")
        self.assertEqual(r.returncode, 1)
        self.assertIn("the login itself did not happen", self.log)
        self.assertNotIn("failure(s)", self.log)
        self.assertIn("OHIO_PASSWORD_LOGIN_PROOF_FAIL", r.stderr)
        self.assertTrue(self.annotation(r).startswith(
            "::error::password login proof failed: FAIL: the login itself did not happen"))

    def test_automatic_login_still_on_fails_before_typing(self):
        r = self.run_proof(FAKE_AUTOLOGIN="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("automatic login is still on", self.log)
        self.assertEqual(self.keys(), [])

    def test_stuck_plymouth_fails_every_target_check(self):
        r = self.run_proof(FAKE_STUCK="1")
        self.assertEqual(r.returncode, 1)
        for line in ("FAIL: systemd jobs still queued",
                     "| 493 plymouth-quit-wait.service start running",
                     "FAIL: plymouth-quit-wait.service is activating",
                     "FAIL: plymouthd is still running",
                     "FAIL: multi-user.target is inactive",
                     "FAIL: graphical.target is inactive",
                     "FAIL: systemctl is-system-running = starting",
                     "FAIL: org.freedesktop.UPower.PowerProfiles did not answer"):
            self.assertIn(line, self.log)
        self.assertNotIn("the login itself did not happen", self.log)
        self.assertIn("OHIO_PASSWORD_LOGIN_PROOF_FAIL", r.stderr)
        annotation = self.annotation(r)
        self.assertTrue(annotation.startswith(
            "::error::password login proof failed: FAIL: systemd jobs still queued"), annotation)
        self.assertIn("; FAIL: plymouth-quit-wait.service is activating; "
                      "FAIL: plymouthd is still running; ", annotation)
        self.assertNotIn("| 493", annotation)
        self.assertLess(len(annotation), 700)

    def test_power_profiles_activation_timeout_fails(self):
        r = self.run_proof(FAKE_PP_TIMEOUT="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL: Power Profiles' D-Bus activation timed out", self.log)
        self.assertIn("1 failure(s)", self.log)

    def test_logout_is_the_request_of_tunas_power_menu(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.logout, [
            f"unix:path=/run/user/{os.getuid()}/bus call --session --dest org.gnome.SessionManager "
            "--object-path /org/gnome/SessionManager --method org.gnome.SessionManager.Logout 0"])
        for line in ("ok: tuna-greeter is back in an active greeter session",
                     "ok: tester has no graphical session left",
                     "ok: no 'Can only be called before user is logged in' in this boot's journal",
                     "ok: no 'Session never registered, failing' in this boot's journal"):
            self.assertIn(line, self.log)

    def assert_only_failure(self, r, failure):
        """The run failed on this one check, and the annotation says so."""
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.log.count("FAIL:"), 1, self.log)
        self.assertTrue(self.annotation(r).startswith(
            f"::error::password login proof failed: FAIL: {failure}"), self.annotation(r))

    def test_logout_refused_fails(self):
        r = self.run_proof(FAKE_LOGOUT_REFUSED="1")
        self.assert_only_failure(r, "the session manager did not accept the logout")
        self.assertIn("Logout has been locked down", self.log)

    def test_greeter_that_never_returns_fails(self):
        for fake in ("FAKE_NO_GREETER", "FAKE_NO_GREETER_PROCESS"):
            with self.subTest(fake):
                r = self.run_proof(**{fake: "1"})
                self.assert_only_failure(r, "no active greeter session with tuna-greeter")
                self.assertIn("ok: tester has no graphical session left", self.log)
                self.assertIn("logout-greeter.png", self.files)

    def test_user_session_that_remains_after_logout_fails(self):
        r = self.run_proof(FAKE_SESSION_STAYS="1")
        self.assert_only_failure(r, "tester still has a graphical session")
        self.assertIn("ok: tuna-greeter is back", self.log)

    def test_unreadable_sessions_do_not_count_as_logged_out(self):
        r = self.run_proof(FAKE_NO_SESSIONS="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL: could not read the login sessions after the logout", self.log)
        self.assertNotIn("has no graphical session left", self.log)

    def test_gdm_errors_in_the_journal_fail(self):
        for message in ("Can only be called before user is logged in",
                        "Session never registered, failing"):
            with self.subTest(message):
                r = self.run_proof(FAKE_GDM_ERROR=message)
                self.assert_only_failure(r, f"this boot's journal has '{message}'")
                self.assertIn(f"| Gdm: {message}", self.log)

    def test_unreadable_journal_after_logout_fails(self):
        r = self.run_proof(FAKE_NO_JOURNAL="1")
        self.assert_only_failure(r, "could not read this boot's journal after the logout")

    def test_untypable_password_is_rejected_without_echoing_it(self):
        r = self.run_proof(password="Secret!")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("a-z0-9", r.stderr)
        self.assertNotIn("Secret!", r.stdout + r.stderr)
        self.assertEqual(self.monitor, [])

    def test_workflow_runs_it_last_and_strictly(self):
        text = WORKFLOW.read_text()
        step = text.split("- name: Password login proof (GDM without automatic login)\n", 1)[1]
        step = step.split("\n      - name:", 1)[0]
        self.assertIn("plain-password-login-proof", step)
        self.assertNotIn("continue-on-error:", step)
        # It reboots the VM, so every other proof comes first.
        after = text.split("plain-password-login-proof", 1)[1]
        self.assertIsNone(re.search(r"run: .*(plain-\w+-proof|valent-proof)", after))
        # Stable promotion calls this workflow and never asks for the proof.
        call = text.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        self.assertNotIn("password_login_proof", call)

    def test_job_summary_reports_both_proofs(self):
        step = WORKFLOW.read_text().split("- name: Write job summary\n", 1)[1]
        step = step.split("\n      - name:", 1)[0]
        env, run = step.split("        run: |\n", 1)
        for name, output, row in (
                ("SYSTEM_PROOF", "system_proof", "System proof"),
                ("PASSWORD_LOGIN_PROOF", "password_login_proof", "Password login proof")):
            self.assertIn(f"{name}: ${{{{ steps.{output}.outcome }}}}\n", env)
            self.assertIn(f'echo "| {row} | ${{{name}}} |"\n', run)


if __name__ == "__main__":
    unittest.main()
