#!/usr/bin/env python3
"""Decide whether auto-promote-stable.yml dispatches promote-stable.yml.

The decision only selects a candidate. promote-stable.yml still verifies the
cosign signatures on both ohio and ohio-nvidia, refuses to move :stable
backwards, runs the live ISO, plain install and LUKS install gates on both
candidate digests and only then copies them to :stable in lockstep. See
docs/ci.md "Automatic stable promotion".

Rules, in order:
  1. A promote-stable.yml or rollback-stable.yml run that has not finished:
     wait for the next trigger.
  2. A rollback that moved :stable after the last promotion: pause. A person
     promotes by hand (`just release --apply`) to resume. A rollback whose
     move job started and did not succeed counts: the job copies :stable
     first, so it may have moved it before it failed.
  3. Candidate: the newest build-ohio.yml run on testing whose sign_final job
     succeeded at least MIN_SOAK_HOURS ago (the soak). Newer builds wait.
  4. Nothing to do when the candidate's digest already is :stable, or the
     candidate is not ahead of the commit :stable was built from.
  5. A candidate whose promotion already failed is retried only while it
     is still the head of testing and no newer signed build is soaking.
     Otherwise a newer build is coming, which is the better bet (e.g. the
     gates on testing check a fix the candidate lacks). Stop after
     MAX_GATE_FAILURES failed promote-stable.yml runs for the candidate: a
     person looks at it.

Prints key=value lines (also to $GITHUB_OUTPUT) and a Markdown summary
(also to $GITHUB_STEP_SUMMARY). Exit 0 for every decision; exit 1 only for
"stop" (a person must act) and for errors.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable

IMAGE = "ghcr.io/tuna-os/ohio"
NVIDIA_IMAGE = "ghcr.io/tuna-os/ohio-nvidia"
REPOSITORY = "tuna-os/ohio"
MIN_SOAK_HOURS = 12
MAX_GATE_FAILURES = 2
MOVE_JOB = "Move :stable to the verified digest"  # promote and rollback both use it
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

Runner = Callable[[list[str]], str]


@dataclass
class Decision:
    action: str  # promote | wait | nothing | pause | stop
    reason: str
    sha: str = ""
    digest: str = ""


def parse_time(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


class Sources:
    """gh and skopeo, through one runner so tests can replace them."""

    def __init__(self, run: Runner, repository: str = REPOSITORY):
        self.run = run
        self.repository = repository

    def runs(self, workflow: str, *extra: str, limit: int = 30) -> list[dict]:
        out = self.run(["gh", "run", "list", "--repo", self.repository, "--workflow", workflow,
                        "--limit", str(limit), *extra, "--json",
                        "databaseId,status,conclusion,createdAt,headSha,displayTitle"])
        return json.loads(out or "[]")

    def job(self, run_id: int, name: str) -> dict | None:
        out = self.run(["gh", "run", "view", str(run_id), "--repo", self.repository,
                        "--json", "jobs"])
        for job in json.loads(out).get("jobs", []):
            if job.get("name") == name:
                return job
        return None

    def compare(self, base: str, head: str) -> str:
        return self.run(["gh", "api", f"repos/{self.repository}/compare/{base}...{head}",
                         "--jq", ".status"]).strip()

    def head(self, branch: str) -> str:
        return self.run(["gh", "api", f"repos/{self.repository}/commits/{branch}", "--jq", ".sha"]).strip()

    def inspect(self, ref: str) -> dict | None:
        try:
            return json.loads(self.run(["skopeo", "inspect", "--no-tags", f"docker://{ref}"]))
        except subprocess.CalledProcessError:
            return None


def last_move(src: Sources, workflow: str, attempted: bool = False) -> dt.datetime | None:
    """Start time of the newest run of workflow whose move job succeeded.

    With attempted, a move job that started and did not succeed counts too.
    The job copies :stable first and the dated tag second, so a failure in
    between leaves :stable moved in a run that failed.
    """
    status = () if attempted else ("--status", "success")
    for run in src.runs(workflow, *status, limit=20):
        job = src.job(run["databaseId"], MOVE_JOB)
        conclusion = (job or {}).get("conclusion")
        if conclusion == "success" or (attempted and conclusion in ("failure", "cancelled", "timed_out")):
            return parse_time(run["createdAt"])
    return None


def decide(src: Sources, now: dt.datetime, notes: list[str]) -> Decision:
    for workflow in ("promote-stable.yml", "rollback-stable.yml"):
        busy = [r for r in src.runs(workflow, limit=10) if r.get("status") != "completed"]
        if busy:
            return Decision("wait", f"{workflow} run {busy[0]['databaseId']} has not finished")

    promoted = last_move(src, "promote-stable.yml")
    rolled_back = last_move(src, "rollback-stable.yml", attempted=True)
    if rolled_back and (promoted is None or rolled_back > promoted):
        return Decision("pause", f"rollback-stable.yml moved :stable on {rolled_back:%Y-%m-%d %H:%M} UTC, "
                                 "after the last promotion. Promote by hand (just release --apply) to resume.")

    stable = src.inspect(f"{IMAGE}:stable")
    stable_digest = stable.get("Digest", "") if stable else ""
    stable_rev = (stable or {}).get("Labels", {}).get("org.opencontainers.image.revision", "")
    notes.append(f"- `{IMAGE}:stable`: `{stable_digest or 'none'}` (`{stable_rev or '?'}`)")

    nvidia_stable = src.inspect(f"{NVIDIA_IMAGE}:stable")
    nvidia_stable_digest = nvidia_stable.get("Digest", "") if nvidia_stable else ""
    nvidia_stable_rev = (nvidia_stable or {}).get("Labels", {}).get("org.opencontainers.image.revision", "")
    notes.append(f"- `{NVIDIA_IMAGE}:stable`: `{nvidia_stable_digest or 'none'}` (`{nvidia_stable_rev or '?'}`)")

    soak = dt.timedelta(hours=MIN_SOAK_HOURS)
    candidate = None
    soaking = 0
    for run in src.runs("build-ohio.yml", "--branch", "testing", "--status", "success"):
        sha = run.get("headSha", "")
        job = src.job(run["databaseId"], "sign_final")
        if not SHA_RE.match(sha) or not job or job.get("conclusion") != "success":
            continue
        signed = parse_time(job["completedAt"])
        age = now - signed
        if age < soak:
            notes.append(f"- `{sha}` (run {run['databaseId']}): signed {age.total_seconds() / 3600:.1f} h ago,"
                         f" soaking until {(signed + soak):%Y-%m-%d %H:%M} UTC")
            soaking += 1
            continue
        candidate = (sha, run["databaseId"], age)
        break
    if candidate is None:
        return Decision("nothing", f"no signed testing build is {MIN_SOAK_HOURS} h old yet")
    sha, run_id, age = candidate
    notes.append(f"- candidate: `{sha}` (build-ohio.yml run {run_id}, signed {age.total_seconds() / 3600:.1f} h ago)")

    image = src.inspect(f"{IMAGE}:{sha}")
    if not image:
        return Decision("stop", f"{IMAGE}:{sha} does not exist", sha)
    digest = image.get("Digest", "")
    nvidia_image = src.inspect(f"{NVIDIA_IMAGE}:{sha}")
    nvidia_digest = nvidia_image.get("Digest", "") if nvidia_image else ""

    # Before the first lockstep NVIDIA build lands, :stable holds the last
    # base-only build (which has no ohio-nvidia:<sha>). Treat that as current
    # rather than stopping every 4 hours on a missing pre-NVIDIA tag.
    base_is_stable = digest == stable_digest or sha == stable_rev
    if base_is_stable and (not nvidia_image or nvidia_digest == nvidia_stable_digest):
        return Decision("nothing", f":stable already is {sha} ({digest})", sha, digest)

    if not nvidia_image:
        return Decision("stop", f"{NVIDIA_IMAGE}:{sha} does not exist", sha)
    if stable_rev and sha != stable_rev:
        status = src.compare(stable_rev, sha)
        if status != "ahead":
            return Decision("nothing", f"{sha} is {status} of :stable's {stable_rev}", sha, digest)
    if nvidia_stable_rev:
        status = src.compare(nvidia_stable_rev, sha)
        if status != "ahead":
            return Decision("nothing", f"{sha} is {status} of {NVIDIA_IMAGE}:stable's {nvidia_stable_rev}", sha, digest)

    failed = [r for r in src.runs("promote-stable.yml", "--status", "failure", limit=30)
              if sha in r.get("displayTitle", "")]
    if failed and (soaking or src.head("testing") != sha):
        return Decision("wait", f"promote-stable.yml already failed for {sha} and testing has moved on;"
                                " wait for a newer build instead of retrying", sha, digest)
    if len(failed) >= MAX_GATE_FAILURES:
        return Decision("stop", f"promote-stable.yml failed {len(failed)} times for {sha}"
                                f" (runs {', '.join(str(r['databaseId']) for r in failed)}). A person must look.",
                        sha, digest)
    return Decision("promote", f"{sha} soaked {age.total_seconds() / 3600:.1f} h and differs from :stable",
                    sha, digest)


def subprocess_runner(args: list[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def main() -> int:
    notes: list[str] = []
    decision = decide(Sources(subprocess_runner, os.environ.get("GITHUB_REPOSITORY", REPOSITORY)),
                      dt.datetime.now(dt.timezone.utc), notes)
    lines = {"action": decision.action, "reason": decision.reason,
             "sha": decision.sha, "digest": decision.digest}
    text = "".join(f"{k}={v}\n" for k, v in lines.items())
    sys.stdout.write(text)
    summary = "\n".join(["### Automatic stable promotion", *notes,
                         f"- **decision: {decision.action}** — {decision.reason}", ""])
    for env, content in (("GITHUB_OUTPUT", text), ("GITHUB_STEP_SUMMARY", summary)):
        if os.environ.get(env):
            with open(os.environ[env], "a", encoding="utf-8") as handle:
                handle.write(content)
    if decision.action == "stop":
        print(f"::error::{decision.reason}")
        return 1
    if decision.action in ("pause",):
        print(f"::warning::{decision.reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
