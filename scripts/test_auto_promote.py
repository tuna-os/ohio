"""Offline tests for scripts/auto_promote.py and auto-promote-stable.yml.

A fake runner answers the gh and skopeo calls from a scenario; nothing
reaches a registry or GitHub.
"""

import datetime as dt
import json
from pathlib import Path
import subprocess
import unittest

from scripts import auto_promote as ap

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/auto-promote-stable.yml"
NOW = dt.datetime(2026, 12, 5, 22, 0, tzinfo=dt.timezone.utc)
NEW, OLD, STABLE = "a" * 40, "b" * 40, "c" * 40
D_NEW, D_OLD, D_STABLE = ("sha256:" + x * 64 for x in "123")


def ago(hours):
    return (NOW - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def base():
    return {
        "promote-stable.yml": [{"databaseId": 50, "status": "completed", "conclusion": "success",
                                "createdAt": ago(48), "headSha": STABLE, "displayTitle": "x"}],
        "rollback-stable.yml": [],
        "build-ohio.yml": [
            {"databaseId": 2, "status": "completed", "conclusion": "success", "createdAt": ago(10),
             "headSha": NEW, "displayTitle": "b"},
            {"databaseId": 1, "status": "completed", "conclusion": "success", "createdAt": ago(30),
             "headSha": OLD, "displayTitle": "b"},
        ],
        "jobs": {50: {ap.MOVE_JOB: ("success", ago(47))},
                 2: {"sign_final": ("success", ago(5))},
                 1: {"sign_final": ("success", ago(24))}},
        "tags": {"stable": (D_STABLE, STABLE), NEW: (D_NEW, NEW), OLD: (D_OLD, OLD)},
        "compare": {f"{STABLE}...{OLD}": "ahead", f"{STABLE}...{NEW}": "ahead"},
    }


class Fake:
    def __init__(self, scenario):
        self.s = scenario
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if args[:3] == ["gh", "run", "list"]:
            workflow = args[args.index("--workflow") + 1]
            runs = self.s[workflow]
            if "--status" in args:
                want = args[args.index("--status") + 1]
                runs = [r for r in runs if r["conclusion"] == want]
            return json.dumps(runs)
        if args[:3] == ["gh", "run", "view"]:
            jobs = self.s["jobs"].get(int(args[3]), {})
            return json.dumps({"jobs": [{"name": n, "conclusion": c, "completedAt": t}
                                        for n, (c, t) in jobs.items()]})
        if args[:2] == ["gh", "api"] and args[2].endswith("/commits/testing"):
            return self.s.get("testing_head", NEW) + "\n"
        if args[:2] == ["gh", "api"]:
            return self.s["compare"].get(args[2].split("/compare/", 1)[1], "diverged") + "\n"
        if args[0] == "skopeo":
            repo_tag = args[-1].removeprefix("docker://")
            repo, tag = repo_tag.rsplit(":", 1)
            table = (self.s["nvidia_tags"] if repo == ap.NVIDIA_IMAGE and "nvidia_tags" in self.s
                     else self.s["tags"])
            if tag not in table:
                raise subprocess.CalledProcessError(1, args)
            digest, rev = table[tag]
            return json.dumps({"Digest": digest, "Labels": {"org.opencontainers.image.revision": rev}})
        raise AssertionError(f"unexpected call {args}")


def decide(scenario):
    fake = Fake(scenario)
    return ap.decide(ap.Sources(fake), NOW, []), fake


class DecideTests(unittest.TestCase):
    def test_promotes_the_newest_build_that_soaked(self):
        d, fake = decide(base())
        self.assertEqual((d.action, d.sha, d.digest), ("promote", OLD, D_OLD))
        # The build signed 5 h ago is too young; nothing ever moves a tag here.
        self.assertFalse(any(a[:2] == ["skopeo", "copy"] or "workflow" == a[1] for a in fake.calls))

    def test_soaked_newest_build_wins(self):
        s = base()
        s["jobs"][2] = {"sign_final": ("success", ago(13))}
        self.assertEqual(decide(s)[0].sha, NEW)

    def test_unsigned_build_is_skipped(self):
        s = base()
        s["jobs"][1] = {"sign_final": ("skipped", ago(24))}
        self.assertEqual(decide(s)[0].action, "nothing")

    def test_nothing_when_stable_is_current(self):
        s = base()
        s["tags"]["stable"] = (D_OLD, OLD)
        self.assertEqual(decide(s)[0].action, "nothing")

    def test_nothing_when_candidate_is_not_ahead_of_stable(self):
        s = base()
        s["compare"][f"{STABLE}...{OLD}"] = "behind"
        self.assertEqual(decide(s)[0].action, "nothing")

    def test_waits_while_a_promotion_or_rollback_runs(self):
        for workflow in ("promote-stable.yml", "rollback-stable.yml"):
            s = base()
            s[workflow] = [{"databaseId": 60, "status": "in_progress", "conclusion": "",
                            "createdAt": ago(1), "headSha": OLD, "displayTitle": "x"}] + s[workflow]
            self.assertEqual(decide(s)[0].action, "wait", workflow)

    def test_pauses_after_a_rollback(self):
        s = base()
        s["rollback-stable.yml"] = [{"databaseId": 70, "status": "completed", "conclusion": "success",
                                     "createdAt": ago(20), "headSha": STABLE, "displayTitle": "r"}]
        s["jobs"][70] = {ap.MOVE_JOB: ("success", ago(20))}
        self.assertEqual(decide(s)[0].action, "pause")
        # A dry-run rollback moved nothing: no pause.
        s["jobs"][70] = {ap.MOVE_JOB: ("skipped", ago(20))}
        self.assertEqual(decide(s)[0].action, "promote")

    def test_pauses_after_a_rollback_that_failed_once_stable_had_moved(self):
        # The move job copies :stable, then the dated tag. A failure between
        # the two leaves :stable rolled back in a failed run, and promoting
        # the soaked build again would undo the rollback.
        for conclusion in ("failure", "cancelled", "timed_out"):
            s = base()
            s["rollback-stable.yml"] = [{"databaseId": 70, "status": "completed", "conclusion": conclusion,
                                         "createdAt": ago(20), "headSha": STABLE, "displayTitle": "r"}]
            s["jobs"][70] = {ap.MOVE_JOB: (conclusion, ago(20))}
            self.assertEqual(decide(s)[0].action, "pause", conclusion)
        # The target failed verification, so the move job never started.
        s["rollback-stable.yml"][0]["conclusion"] = "failure"
        s["jobs"][70] = {ap.MOVE_JOB: ("skipped", ago(20))}
        self.assertEqual(decide(s)[0].action, "promote")
        # A promotion by hand after it resumes, as after any rollback.
        s["jobs"][70] = {ap.MOVE_JOB: ("failure", ago(20))}
        s["promote-stable.yml"][0]["createdAt"] = ago(2)
        self.assertNotEqual(decide(s)[0].action, "pause")

    def test_a_promotion_that_failed_does_not_end_the_pause(self):
        # Only a promotion whose move job succeeded resumes.
        s = base()
        s["rollback-stable.yml"] = [{"databaseId": 70, "status": "completed", "conclusion": "success",
                                     "createdAt": ago(20), "headSha": STABLE, "displayTitle": "r"}]
        s["jobs"][70] = {ap.MOVE_JOB: ("success", ago(20))}
        s["promote-stable.yml"] = [{"databaseId": 80, "status": "completed", "conclusion": "failure",
                                    "createdAt": ago(2), "headSha": OLD, "displayTitle": "x"}] + s["promote-stable.yml"]
        s["jobs"][80] = {ap.MOVE_JOB: ("failure", ago(2))}
        self.assertEqual(decide(s)[0].action, "pause")

    def test_a_failed_candidate_waits_for_a_newer_soaking_build(self):
        s = base()
        s["promote-stable.yml"] = [{"databaseId": 81, "status": "completed", "conclusion": "failure",
                                    "createdAt": ago(3), "headSha": STABLE,
                                    "displayTitle": f"Promote {OLD} to stable (dry run)"}] + s["promote-stable.yml"]
        self.assertEqual(decide(s)[0].action, "wait")

    def test_a_failed_candidate_waits_while_testing_has_moved_on(self):
        s = base()
        del s["build-ohio.yml"][0]  # no newer build soaking, but testing is at NEW
        s["promote-stable.yml"] = [{"databaseId": 81, "status": "completed", "conclusion": "failure",
                                    "createdAt": ago(3), "headSha": STABLE,
                                    "displayTitle": f"Promote {OLD} to stable"}] + s["promote-stable.yml"]
        self.assertEqual(decide(s)[0].action, "wait")
        s["testing_head"] = OLD  # the candidate is still testing's head: retry once
        self.assertEqual(decide(s)[0].action, "promote")

    def test_stops_after_two_failed_promotions_of_the_candidate(self):
        s = base()
        del s["build-ohio.yml"][0]  # no newer build soaking
        s["testing_head"] = OLD
        fail = {"status": "completed", "conclusion": "failure", "createdAt": ago(3), "headSha": STABLE,
                "displayTitle": f"Promote {OLD} to stable"}
        s["promote-stable.yml"] = [dict(fail, databaseId=81)] + s["promote-stable.yml"]
        self.assertEqual(decide(s)[0].action, "promote")
        s["promote-stable.yml"] = [dict(fail, databaseId=82)] + s["promote-stable.yml"]
        self.assertEqual(decide(s)[0].action, "stop")

    def test_stops_when_nvidia_candidate_tag_is_missing(self):
        s = base()
        s["nvidia_tags"] = {"stable": (D_STABLE, STABLE)}
        d, _ = decide(s)
        self.assertEqual(d.action, "stop")
        self.assertIn(f"{ap.NVIDIA_IMAGE}:{OLD} does not exist", d.reason)

    def test_pre_nvidia_stable_returns_nothing_even_without_nvidia_tag(self):
        s = base()
        s["tags"]["stable"] = (D_OLD, OLD)
        s["nvidia_tags"] = {}
        self.assertEqual(decide(s)[0].action, "nothing")

    def test_promotes_when_base_is_at_sha_but_nvidia_stable_is_not_yet_set(self):
        s = base()
        s["tags"]["stable"] = (D_OLD, OLD)
        s["nvidia_tags"] = {OLD: ("sha256:" + "9" * 64, OLD)}
        d, _ = decide(s)
        self.assertEqual((d.action, d.sha), ("promote", OLD))

    def test_nothing_when_candidate_is_not_ahead_of_nvidia_stable(self):
        s = base()
        s["nvidia_tags"] = {"stable": ("sha256:" + "8" * 64, NEW), OLD: ("sha256:" + "9" * 64, OLD)}
        s["compare"][f"{NEW}...{OLD}"] = "behind"
        self.assertEqual(decide(s)[0].action, "nothing")


class WorkflowContractTests(unittest.TestCase):
    def test_only_dispatches_promote_stable(self):
        text = WORKFLOW.read_text()
        self.assertNotIn("packages: write", text)
        self.assertNotIn("secrets", text)
        self.assertNotIn("skopeo copy", text)
        self.assertIn("gh workflow run promote-stable.yml", text)
        self.assertIn("if: steps.decide.outputs.action == 'promote'", text)
        self.assertIn("inputs.dry_run && 'true' || 'false'", text)
        self.assertIn("        type: boolean\n        default: true\n", text)

    def test_promote_stable_names_the_candidate_in_its_run_name(self):
        text = (ROOT / ".github/workflows/promote-stable.yml").read_text()
        self.assertIn("run-name: \"Promote ${{ inputs.target_sha ||", text)


if __name__ == "__main__":
    unittest.main()
