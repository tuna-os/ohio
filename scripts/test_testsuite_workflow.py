"""The nightly Testsuite run must exercise a real update (ohio#380)."""

import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/testsuite.yml"


class TestsuiteWorkflowTest(unittest.TestCase):
    def setUp(self):
        triggers, job = WORKFLOW.read_text().split("\n    with:\n", 1)
        self.dispatch_default = re.search(r"^        default: '(.+)'$", triggers, re.M)[1]
        self.inputs = dict(re.findall(r"^      ([\w-]+): (.+)$", job, re.M))

    def test_lifecycle_upgrades_a_fixed_base_to_the_candidate(self):
        # Without a distinct target-image `bootc upgrade` is a no-op and every
        # upgrade and rollback scenario fails. The base is one fixed Ohio image,
        # by tag or digest, and never the candidate.
        base = self.inputs["image"]
        self.assertRegex(base, r"^ghcr\.io/tuna-os/ohio(:[\w.-]+|@sha256:[0-9a-f]{64})$")
        self.assertNotEqual(base, self.dispatch_default)
        target = self.inputs.get("target-image", "")
        self.assertNotEqual(base, target)
        self.assertIn("inputs.image", target)
        self.assertIn("github.event.workflow_run.head_sha", target)

    def test_only_suites_that_can_run_on_ohio(self):
        # common skips every scenario on an image name it does not know.
        self.assertEqual(self.inputs["suites"], "lifecycle")

    def test_excludes_only_the_updater_timer_scenario(self):
        # The pinned testsuite masks uupd.timer on composefs images and counts
        # only bootc/ostree timers. No other scenario may be filtered out.
        self.assertEqual(self.inputs.get("extra-tags"), "'~autoupdate'")


if __name__ == "__main__":
    unittest.main()
