"""The nightly Testsuite run must exercise a real update (ohio#380)."""

import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/testsuite.yml"


class TestsuiteWorkflowTest(unittest.TestCase):
    def setUp(self):
        job = WORKFLOW.read_text().split("\n    with:\n", 1)[1]
        self.inputs = dict(re.findall(r"^      ([\w-]+): (.+)$", job, re.M))

    def test_lifecycle_upgrades_from_stable_to_the_candidate(self):
        # Without a target-image `bootc upgrade` is a no-op and every upgrade
        # and rollback scenario fails.
        self.assertEqual(self.inputs["image"], "ghcr.io/tuna-os/ohio:stable")
        target = self.inputs.get("target-image", "")
        self.assertIn("inputs.image", target)
        self.assertIn("github.event.workflow_run.head_sha", target)

    def test_only_suites_that_can_run_on_ohio(self):
        # common skips every scenario on an image name it does not know.
        self.assertEqual(self.inputs["suites"], "lifecycle")


if __name__ == "__main__":
    unittest.main()
