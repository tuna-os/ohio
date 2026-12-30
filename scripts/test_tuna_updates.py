"""Automatic updates (elements/tuna/updates.bst, files/tuna/updates/)."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/updates/tuna-update"
SAME_DIGEST = "error: Target image has the same fs-verity digest as the existing staged deployment"

STUB = """#!/usr/bin/bash
name="${0##*/}"
echo "$name $*" >> "$CALLS"
err="STUB_${name^^}_ERR"; out="STUB_${name^^}_OUT"; rc="STUB_${name^^}_RC"
[ -z "${!err:-}" ] || echo "${!err}" >&2
[ -z "${!out:-}" ] || echo "${!out}"
exit "${!rc:-0}"
"""


class TunaUpdate(unittest.TestCase):
    def run_script(self, action, **env):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("bootc", "flatpak", "busctl", "systemctl"):
                (Path(tmp) / name).write_text(STUB)
                (Path(tmp) / name).chmod(0o755)
            calls = Path(tmp) / "calls"
            calls.touch()
            done = subprocess.run(
                ["bash", str(SCRIPT), action], capture_output=True, text=True,
                env={"PATH": f"{tmp}:{os.environ['PATH']}", "CALLS": str(calls),
                     "TUNA_UPDATE_RUN": f"{tmp}/run", **env})
            published = Path(tmp) / "run/bootc-status.json"
            self.published = published.read_text() if published.exists() else None
            return done.returncode, calls.read_text().splitlines()

    def test_system_stages_and_never_reboots(self):
        rc, calls = self.run_script("system")
        self.assertEqual(rc, 0)
        self.assertIn("bootc upgrade --quiet", calls)
        self.assertIn("flatpak update --system -y --noninteractive", calls)
        self.assertFalse([c for c in calls if "apply" in c or "reboot" in c])

    def test_the_image_status_is_published_for_the_shell(self):
        self.run_script("system", STUB_BOOTC_OUT='{"status":{}}')
        self.assertEqual(self.published, '{"status":{}}\n')
        self.run_script("user")
        self.assertIsNone(self.published)

    def test_already_up_to_date_is_success(self):
        rc, _ = self.run_script("system", STUB_BOOTC_RC="1", STUB_BOOTC_ERR=SAME_DIGEST)
        self.assertEqual(rc, 0)

    def test_an_image_failure_fails_but_flatpaks_still_update(self):
        rc, calls = self.run_script("system", STUB_BOOTC_RC="1", STUB_BOOTC_ERR="no network")
        self.assertEqual(rc, 1)
        self.assertIn("flatpak update --system -y --noninteractive", calls)

    def test_a_flatpak_failure_does_not_fail(self):
        for action in ("system", "user"):
            rc, calls = self.run_script(action, STUB_FLATPAK_RC="1")
            self.assertEqual(rc, 0, action)
            self.assertEqual(sum(c.startswith("flatpak ") for c in calls), 2)

    def test_metered_connections_are_left_alone(self):
        for answer, rc in (("u 1", 1), ("u 3", 1), ("u 2", 0), ("u 4", 0), ("u 0", 0)):
            self.assertEqual(self.run_script("unmetered", STUB_BUSCTL_OUT=answer)[0], rc, answer)

    def test_the_timer_is_the_switch(self):
        self.assertEqual(self.run_script("allowed")[0], 0)
        self.assertNotEqual(self.run_script("allowed", STUB_SYSTEMCTL_RC="1")[0], 0)


class Enablement(unittest.TestCase):
    """A timer nothing wants never runs: the user one has no [Install]."""

    def test_both_timers_are_switched_on_by_the_image(self):
        element = (ROOT / "elements/tuna/updates.bst").read_text()
        self.assertIn("ln -s ../tuna-update-flatpak.timer", element)
        self.assertIn("enable tuna-update.timer", element)


def proof_section(start, end):
    text = (ROOT / "scripts/system-proof.sh").read_text()
    return text[text.index(start):text.index(end)]


class SystemProof(unittest.TestCase):
    """The new sections of scripts/system-proof.sh, with stubbed commands."""

    def run_section(self, section, **stubs):
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in stubs.items():
                path = Path(tmp) / name.replace("_", "-")
                path.write_text("#!/bin/bash\n" + body + "\n")
                path.chmod(0o755)
            script = ("fails=0; shell=runa-tuna\n"
                      'ok() { echo "ok: $*"; }\n'
                      'fail() { echo "FAIL: $*"; fails=$((fails+1)); }\n'
                      + section + 'echo "fails=$fails"\n')
            return subprocess.run(
                ["bash", "-c", script], capture_output=True, text=True, timeout=60,
                env={"PATH": f"{tmp}:{os.environ['PATH']}"}).stdout

    def known(self, runa_tuna):
        section = proof_section('echo "Known issues"', 'echo "System targets"')
        return self.run_section(section, runa_tuna=runa_tuna)

    def test_a_second_shell_is_reported_without_failing(self):
        out = self.known("echo 'runa-tuna: dock shown'")
        self.assertIn("KNOWN: runa-tuna --version starts a second shell", out)
        self.assertIn("fails=0", out)

    def test_a_kept_transient_notification_is_reported(self):
        section = proof_section('echo "Known issues"', 'echo "System targets"')
        with tempfile.TemporaryDirectory() as home:
            queue = Path(home) / ".local/state/tuna-shell/notifications.json"
            queue.parent.mkdir(parents=True)
            out = self.run_section(
                f'HOME={home}\n' + section, sleep="exit 0",
                notify_send=f'echo "${{@: -1}}" >> {queue}', runa_tuna="exit 0")
        self.assertIn("KNOWN: a transient notification is kept", out)
        self.assertIn("fails=0", out)

    def test_a_fixed_version_flag_is_noticed(self):
        self.assertIn("FIXED: runa-tuna --version",
                      self.known("echo 'runa-tuna 0.1.0'"))

    def indicator(self, binary, mode):
        section = proof_section('echo "Automatic updates"', 'echo "System targets"')
        with tempfile.TemporaryDirectory() as tmp:
            runa = Path(tmp) / "runa"
            runa.write_bytes(binary)
            return self.run_section(
                f"OHIO_SYSTEM_PROOF={mode}\n"
                + section.replace("/usr/bin/runa-tuna", str(runa)),
                systemctl="exit 0", notify_send="exit 1", runa_tuna="exit 0")

    def test_a_shell_without_the_update_indicator_fix_fails(self):
        out = self.indicator(b"\0bootc status\0", "required")
        self.assertIn("FAIL: the update indicator never shows", out)

    def test_a_shell_reading_the_published_status_passes(self):
        out = self.indicator(b"\0/run/tuna-update/bootc-status.json\0", "required")
        self.assertIn("ok: the update indicator reads", out)
        self.assertNotIn("FAIL: the update indicator", out)

    def test_an_older_payload_is_skipped_when_the_proof_is_optional(self):
        out = self.indicator(b"\0bootc status\0", "optional")
        self.assertIn("skipped: the installed payload predates the update indicator fix", out)
        self.assertNotIn("FAIL: the update indicator", out)


if __name__ == "__main__":
    unittest.main()
