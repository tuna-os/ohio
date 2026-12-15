"""Offline checks for scripts/cas-restore-stream.sh.

The script wraps `cas_transport.py` from tuna-os/bst-ci. build-ohio.yml reads
its exit status (1 means no manifest, so try another tag) and reads its
BST_CI_COMMIT line, so both are contracts. A stub stands in for the transport.
"""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cas-restore-stream.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "build-ohio.yml"
REF = "ghcr.io/tuna-os/ohio/cache-core:latest"

# Records its argv, then exits as the test asks.
STUB = """#!/usr/bin/env python3
import os, sys
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(int(os.environ.get("STUB_" + sys.argv[1].upper() + "_STATUS", "0")))
"""


class CasRestoreStreamTests(unittest.TestCase):
    def run_script(self, *args, **stub_env):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stub = root / "cas_transport.py"
            stub.write_text(STUB)
            log = root / "calls.log"
            env = {
                key: value for key, value in os.environ.items()
                if not key.startswith(("CAS_", "STUB_"))
            }
            env.update(
                HOME=str(root), CAS_TRANSPORT=str(stub), STUB_LOG=str(log),
                **stub_env,
            )
            result = subprocess.run(
                ["bash", str(SCRIPT), *args],
                env=env, capture_output=True, text=True, timeout=30,
            )
            calls = log.read_text().splitlines() if log.exists() else []
            return result, calls, root

    def test_streams_into_the_given_cache_directory(self):
        result, calls, _ = self.run_script(REF, "/var/cache/bst")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [f"exists {REF}", f"restore {REF} /var/cache/bst"])

    def test_cache_directory_defaults_under_home(self):
        result, calls, root = self.run_script(REF)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            calls[-1], f"restore {REF} {root}/.cache/buildstream"
        )

    def test_missing_manifest_exits_one_without_restoring(self):
        # build_final falls back from the cache-key tag to :latest on status 1.
        result, calls, _ = self.run_script(REF, STUB_EXISTS_STATUS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"no manifest for {REF}", result.stderr)
        self.assertEqual(calls, [f"exists {REF}"])

    def test_restore_failure_is_not_reported_as_success(self):
        result, calls, _ = self.run_script(REF, STUB_RESTORE_STATUS="3")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(calls[-1].split()[0], "restore")

    def test_ref_is_required(self):
        result, calls, _ = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage:", result.stderr)
        self.assertEqual(calls, [])


class BstCiPinTests(unittest.TestCase):
    def test_script_pin_is_what_the_workflow_extracts(self):
        # The workflow runs `sed -n 's/^BST_CI_COMMIT=//p'` on the script, so a
        # reformatted assignment would leave it with an empty commit.
        extracted = re.findall(
            r"^BST_CI_COMMIT=(.*)$", SCRIPT.read_text(), re.MULTILINE
        )
        self.assertEqual(len(extracted), 1)
        self.assertRegex(extracted[0], r"^[0-9a-f]{40}$")

    def test_script_pin_matches_the_multirunner_build_pin(self):
        # The script says to keep these equal: the restore must read archives
        # in the layout the build workflow pushed them in.
        script_pin = re.search(
            r"^BST_CI_COMMIT=(\S+)$", SCRIPT.read_text(), re.MULTILINE
        ).group(1)
        workflow_pins = set(re.findall(
            r"tuna-os/bst-ci/\.github/workflows/multirunner-build\.yml@([0-9a-f]{40})",
            WORKFLOW.read_text(),
        ))
        self.assertEqual(workflow_pins, {script_pin})


if __name__ == "__main__":
    unittest.main()
