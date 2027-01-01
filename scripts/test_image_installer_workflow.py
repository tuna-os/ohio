"""The installer image must be published on a schedule (ohio#497)."""

import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/image-installer.yml"


class ImageInstallerWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text()

    def test_scheduled_monthly_at_most(self):
        # The called workflow keeps five dated tags and deletes older ones,
        # also a digest that Escape Hatch still pins. A faster schedule would
        # shorten the life of a pin below about five months.
        crons = re.findall(r"^    - cron: '(.+)'$", self.text, re.M)
        self.assertEqual(len(crons), 1)
        _, _, day, month, weekday = crons[0].split()
        self.assertRegex(day, r"^\d+$")
        self.assertEqual((month, weekday), ("*", "*"))

    def test_scheduled_run_publishes_and_dispatch_keeps_its_input(self):
        self.assertIn(
            "publish: ${{ github.event_name == 'schedule' || inputs.publish }}",
            self.text,
        )
        self.assertRegex(self.text, r"publish:\n(        .*\n)*?        default: false\n")

    def test_called_workflow_and_scripts_share_a_commit_with_the_fix(self):
        uses = re.findall(r"image-installer\.yml@([0-9a-f]{40})$", self.text, re.M)
        refs = re.findall(r"^      tunaos_ref: ([0-9a-f]{40})$", self.text, re.M)
        self.assertEqual(len(uses), 1)
        self.assertEqual(uses, refs)
        # c8eb4217 predates tuna-os/tunaOS#6529: its installer medium does
        # not ask for a passphrase with Secure Boot off (ohio#590).
        self.assertNotEqual(uses[0], "c8eb42170503ea21e9f3d93e373df78ec612906f")
        # f099ac4c has the fix, but its test scripts cannot get ohio:tuna
        # through that install, so it publishes nothing (tunaOS#6581).
        self.assertNotEqual(uses[0], "f099ac4c112c30200bef6cd87468b19d109037c5")
        # 8706833f bakes tunaOS's app list, not Ohio's: no Blueshell, the only
        # terminal, after an offline install (tunaOS#6621).
        self.assertNotEqual(uses[0], "8706833f0758dee7c747c2b74eb784fd5c0723ae")


if __name__ == "__main__":
    unittest.main()
