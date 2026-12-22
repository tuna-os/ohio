"""password-login-proof.sh: its login driving, its checks, and its CI wiring.

A fake sshpass runs each guest command locally, with systemctl, loginctl and
the rest stubbed; a fake socat records what reaches the QEMU monitor. The fake
greeter opens a session once the password and Return arrive.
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
        echo "3 1000 tester - - no"
        [ -e "$FAKE/loggedin" ] || echo "c1 60578 gdm-greeter seat0 tty1 no"
        if [ -e "$FAKE/loggedin" ] || [ "${FAKE_AUTOLOGIN:-0}" = 1 ]; then echo "4 1000 tester seat0 tty2 no"; fi ;;
    show-session)
        case "$2" in
            3) printf 'Name=tester\nService=sshd\nType=tty\nClass=user\nState=active\n' ;;
            c1) printf 'Name=gdm-greeter\nService=gdm-launch-environment\nType=wayland\nClass=greeter\nState=active\n' ;;
            4) printf 'Name=tester\nService=gdm-password\nType=wayland\nClass=user\nState=active\n' ;;
        esac ;;
esac
''',
    "pgrep": r'''
case "$*" in
    *tuna-greeter*) exit 0 ;;
    *plymouthd*) [ "${FAKE_STUCK:-0}" = 1 ] && echo 321 && exit 0; exit 1 ;;
esac
exit 1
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
    "gdbus": '[ "${FAKE_STUCK:-0}" = 0 ]\n',
    "journalctl": r'''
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
                         "boot targets reached, Power Profiles answered")
        self.assertIn("OHIO_PASSWORD_LOGIN_PROOF_PASS", r.stdout)
        self.assertIn("0 failure(s)", self.log)
        self.assertNotIn("FAIL", self.log)
        self.assertEqual(self.keys(), ["ret", *PASSWORD, "ret"])
        self.assertEqual(self.conf, "[daemon]\nFallbackSession=tuna\n")
        self.assertLessEqual({"greeter.png", "session.png"}, self.files)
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
