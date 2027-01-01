"""Offline tests for Ohio's promote-stable.yml and rollback-stable.yml.

The workflow steps run as written, with stub skopeo, cosign and gh commands
that log their calls. Nothing reaches a registry or GitHub.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
PROMOTE = WORKFLOWS / "promote-stable.yml"
ROLLBACK = WORKFLOWS / "rollback-stable.yml"
BUILD_ISO = WORKFLOWS / "build-iso.yml"
PLAIN_E2E = WORKFLOWS / "test-plain-install.yml"
LUKS_E2E = WORKFLOWS / "test-luks-install.yml"
IMAGE = "ghcr.io/tuna-os/ohio"
IMAGE_NVIDIA = "ghcr.io/tuna-os/ohio-nvidia"
IDENTITY = "https://github.com/tuna-os/ohio/.github/workflows/build-ohio.yml@refs/heads/testing"
SHA = "a" * 40
OLD_SHA = "b" * 40
DIGEST = "sha256:" + "1" * 64
NVIDIA_DIGEST = "sha256:" + "2" * 64
OTHER_DIGEST = "sha256:" + "f" * 64

STUB = textwrap.dedent('''\
    import json, os, sys
    from pathlib import Path
    tool, args = Path(sys.argv[0]).name, sys.argv[1:]
    with Path(os.environ["STUB_LOG"]).open("a") as log:
        log.write(json.dumps([tool] + args) + "\\n")
    state = Path(os.environ["STUB_STATE"])
    s = json.loads(state.read_text())
    if tool == "skopeo" and args[:2] == ["inspect", "--no-tags"]:
        ref = args[-1].removeprefix("docker://")
        repo, tag = ref.rsplit(":", 1)
        tags = s["nvidia_tags"] if (repo.endswith("/ohio-nvidia") and "nvidia_tags" in s) else s["tags"]
        if tag not in tags:
            print("manifest unknown", file=sys.stderr)
            sys.exit(1)
        digest, revision = tags[tag]
        if "--format" in args:
            print(digest)
        else:
            labels = {"org.opencontainers.image.revision": revision} if revision else {}
            print(json.dumps({"Digest": digest, "Labels": labels}))
    elif tool == "skopeo" and args[:1] == ["copy"]:
        # Record where the tag now points, so the step's own check sees it.
        dst_repo, dst_tag = args[-1].removeprefix("docker://").rsplit(":", 1)
        is_nvidia = dst_repo.endswith("/ohio-nvidia")
        land_key = "copy_lands_nvidia" if (is_nvidia and "copy_lands_nvidia" in s) else "copy_lands"
        landed = s.get(land_key) or args[-2].rsplit("@", 1)[1]
        tags = s["nvidia_tags"] if (is_nvidia and "nvidia_tags" in s) else s["tags"]
        tags[dst_tag] = [landed, ""]
        state.write_text(json.dumps(s))
    elif tool == "cosign" and "--key" in args:
        is_nvidia = "/ohio-nvidia@" in args[-1]
        key = "nvidia_key_signed" if (is_nvidia and "nvidia_key_signed" in s) else "key_signed"
        sys.exit(0 if s.get(key, True) else 1)
    elif tool == "cosign":
        is_nvidia = "/ohio-nvidia@" in args[-1]
        key = "nvidia_signed" if (is_nvidia and "nvidia_signed" in s) else "signed"
        sys.exit(0 if s.get(key, True) else 1)
    elif tool == "gh" and args[:2] == ["run", "list"]:
        print("\\n".join(f"{r['id']} {r['sha']}" for r in s["runs"]))
    elif tool == "gh" and args[:2] == ["run", "view"]:
        print(1 if int(args[2]) in s["signed_runs"] else 0)
    elif tool == "gh" and args[:1] == ["api"] and "/contents/" in args[-1]:
        print(s.get("key", "-----BEGIN PUBLIC KEY-----\\nAAAA\\n-----END PUBLIC KEY-----"))
    elif tool == "gh" and args[:1] == ["api"]:
        print(s["compare"].get(args[1].split("/compare/", 1)[1], "diverged"))
    else:
        sys.exit(99)
    ''')


def workflow_env(text):
    block = text.split("\nenv:\n", 1)[1].split("\n\n", 1)[0]
    return dict(line.strip().split(": ", 1) for line in block.splitlines())


def step_script(text, name):
    step = text.split(f"      - name: {name}\n", 1)[1]
    body = step.split("        run: |\n", 1)[1].splitlines(keepends=True)
    end = next((i for i, line in enumerate(body)
                if line.strip() and not line.startswith(" " * 10)), len(body))
    return textwrap.dedent("".join(body[:end]))


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq"),
                     "bash and jq are required to exercise the workflow steps")
class StepTests(unittest.TestCase):
    def run_step(self, workflow, name, scenario, **env):
        text = workflow.read_text()
        script = step_script(text, name)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            log, output, summary, state = (root / "log", root / "output",
                                           root / "summary", root / "state")
            for path in (log, output, summary):
                path.touch()
            state.write_text(json.dumps(scenario))
            for tool in ("skopeo", "cosign", "gh"):
                stub = root / tool
                stub.write_text(f"#!{sys.executable}\n" + STUB)
                stub.chmod(0o700)
            full_env = dict(os.environ, **workflow_env(text), **env,
                            PATH=str(root) + os.pathsep + os.environ["PATH"],
                            STUB_LOG=str(log), STUB_STATE=str(state),
                            GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary),
                            GITHUB_REPOSITORY="tuna-os/ohio")
            result = subprocess.run(["bash", "-c", script], cwd=root, env=full_env,
                                    capture_output=True, text=True, timeout=30)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            return result, calls, output.read_text()


class VerifyTests(StepTests):
    NAME = "Resolve and verify the image digest"

    def test_both_workflows_verify_the_same_way(self):
        self.assertEqual(step_script(PROMOTE.read_text(), self.NAME),
                         step_script(ROLLBACK.read_text(), self.NAME))
        for workflow in (PROMOTE, ROLLBACK):
            env = workflow_env(workflow.read_text())
            self.assertEqual(env["IMAGE"], IMAGE)
            self.assertEqual(env["IMAGE_NVIDIA"], IMAGE_NVIDIA)
            self.assertEqual(env["COSIGN_IDENTITY"], IDENTITY)

    def test_verifies_the_exact_identity_on_the_digest(self):
        result, calls, output = self.run_step(
            ROLLBACK, self.NAME,
            {"tags": {SHA: [DIGEST, SHA]}, "nvidia_tags": {SHA: [NVIDIA_DIGEST, SHA]}},
            SHA=SHA)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output, f"digest={DIGEST}\ndigest_nvidia={NVIDIA_DIGEST}\n")
        self.assertEqual(calls[-3], [
            "cosign", "verify",
            "--certificate-identity", IDENTITY,
            "--certificate-oidc-issuer", "https://token.actions.githubusercontent.com",
            "--certificate-github-workflow-sha", SHA,
            f"{IMAGE}@{DIGEST}"])
        self.assertEqual(calls[-1], [
            "cosign", "verify",
            "--certificate-identity", IDENTITY,
            "--certificate-oidc-issuer", "https://token.actions.githubusercontent.com",
            "--certificate-github-workflow-sha", SHA,
            f"{IMAGE_NVIDIA}@{NVIDIA_DIGEST}"])

    def test_unsigned_digest_is_refused(self):
        result, _, output = self.run_step(
            ROLLBACK, self.NAME, {"tags": {SHA: [DIGEST, SHA]}, "signed": False}, SHA=SHA)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output, "")
        result, _, output = self.run_step(
            ROLLBACK, self.NAME,
            {"tags": {SHA: [DIGEST, SHA]}, "nvidia_tags": {SHA: [NVIDIA_DIGEST, SHA]},
             "nvidia_signed": False},
            SHA=SHA)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"digest={DIGEST}\n", output)
        self.assertNotIn("digest_nvidia=", output)

    def test_missing_tag_and_bad_sha_are_refused(self):
        result, _, _ = self.run_step(ROLLBACK, self.NAME, {"tags": {}}, SHA=SHA)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"::error::{IMAGE}:{SHA} not found", result.stdout)
        result, _, _ = self.run_step(
            ROLLBACK, self.NAME, {"tags": {SHA: [DIGEST, SHA]}, "nvidia_tags": {}}, SHA=SHA)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"::error::{IMAGE_NVIDIA}:{SHA} not found", result.stdout)
        result, calls, _ = self.run_step(ROLLBACK, self.NAME, {"tags": {}}, SHA="main")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(calls, [])


class KeySignatureTests(StepTests):
    """The signature installed systems check (policy.json), not only the keyless one."""

    NAME = "Check the signature installed systems require"
    KEY_PATH = "repos/tuna-os/ohio/contents/files/tuna/signing/tuna-os.pub?ref=testing"

    def check(self, workflow, **scenario):
        result, calls, _ = self.run_step(
            workflow, self.NAME, {"tags": {}, **scenario},
            DIGEST=DIGEST, DIGEST_NVIDIA=NVIDIA_DIGEST, ON_MISSING=self.mode(workflow))
        return result, calls

    @staticmethod
    def mode(workflow):
        step = workflow.read_text().split(f"      - name: {KeySignatureTests.NAME}\n", 1)[1]
        return step.split("          ON_MISSING: ", 1)[1].split("\n", 1)[0]

    def test_both_workflows_check_the_same_way_with_the_key_from_testing(self):
        self.assertEqual(step_script(PROMOTE.read_text(), self.NAME),
                         step_script(ROLLBACK.read_text(), self.NAME))
        for workflow in (PROMOTE, ROLLBACK):
            result, calls = self.check(workflow)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(calls[0], ["gh", "api", "-H", "Accept: application/vnd.github.raw", self.KEY_PATH])
            self.assertEqual(calls[1][:3], ["cosign", "verify", "--key"])
            # The legacy .sig attachment containers/image reads, not the keyless bundle.
            self.assertEqual(calls[1][4:], ["--new-bundle-format=false", f"{IMAGE}@{DIGEST}"])
            self.assertEqual(calls[2][:3], ["cosign", "verify", "--key"])
            self.assertEqual(calls[2][4:], ["--new-bundle-format=false", f"{IMAGE_NVIDIA}@{NVIDIA_DIGEST}"])

    def test_promotion_refuses_a_digest_installed_systems_would_refuse(self):
        self.assertEqual(self.mode(PROMOTE), "fail")
        result, _ = self.check(PROMOTE, key_signed=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::", result.stdout)
        result, _ = self.check(PROMOTE, nvidia_key_signed=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::", result.stdout)

    def test_rollback_says_so_and_still_moves_stable(self):
        # AGENTS.md: keep rollback-stable.yml working. Systems without the
        # policy and new installs still take the target.
        self.assertEqual(self.mode(ROLLBACK), "warn")
        result, _ = self.check(ROLLBACK, key_signed=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("::warning::", result.stdout)
        self.assertIn("installed systems that check it refuse this image", result.stdout)

    def test_a_key_that_cannot_be_read_fails_either_way(self):
        for workflow in (PROMOTE, ROLLBACK):
            result, calls = self.check(workflow, key="Not Found")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(len(calls), 1)

    def test_it_runs_after_the_keyless_check_and_before_any_tag_moves(self):
        for workflow in (PROMOTE, ROLLBACK):
            text = workflow.read_text()
            self.assertLess(text.index("      - name: Resolve and verify the image digest\n"),
                            text.index(f"      - name: {self.NAME}\n"))
            self.assertLess(text.index(f"      - name: {self.NAME}\n"), text.index("      - name: Copy the verified digest to the stable tags\n"))


class CopyTests(StepTests):
    NAME = "Copy the verified digest to the stable tags"

    def test_copies_by_digest_and_checks_each_tag(self):
        for workflow, dated in ((PROMOTE, "stable-2"), (ROLLBACK, "stable-rollback-2")):
            with self.subTest(workflow=workflow.name):
                result, calls, _ = self.run_step(
                    workflow, self.NAME, {"tags": {}, "nvidia_tags": {}},
                    SHA=SHA, DIGEST=DIGEST, DIGEST_NVIDIA=NVIDIA_DIGEST)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                copies = [c for c in calls if c[1] == "copy"]
                self.assertEqual(len(copies), 4)
                for copy in copies[:2]:
                    self.assertEqual(copy[:5], ["skopeo", "copy", "--preserve-digests", "--all",
                                                f"docker://{IMAGE}@{DIGEST}"])
                for copy in copies[2:]:
                    self.assertEqual(copy[:5], ["skopeo", "copy", "--preserve-digests", "--all",
                                                f"docker://{IMAGE_NVIDIA}@{NVIDIA_DIGEST}"])
                self.assertEqual(copies[0][5], f"docker://{IMAGE}:stable")
                self.assertTrue(copies[1][5].startswith(f"docker://{IMAGE}:{dated}"), copies[1])
                self.assertEqual(copies[2][5], f"docker://{IMAGE_NVIDIA}:stable")
                self.assertTrue(copies[3][5].startswith(f"docker://{IMAGE_NVIDIA}:{dated}"), copies[3])

    def test_tag_that_lands_on_another_digest_fails(self):
        for workflow in (PROMOTE, ROLLBACK):
            with self.subTest(workflow=workflow.name):
                result, _, _ = self.run_step(workflow, self.NAME,
                                             {"tags": {}, "nvidia_tags": {}, "copy_lands": OTHER_DIGEST},
                                             SHA=SHA, DIGEST=DIGEST, DIGEST_NVIDIA=NVIDIA_DIGEST)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"::error::{IMAGE}:stable is {OTHER_DIGEST}", result.stdout)
                result, _, _ = self.run_step(workflow, self.NAME,
                                             {"tags": {}, "nvidia_tags": {}, "copy_lands_nvidia": OTHER_DIGEST},
                                             SHA=SHA, DIGEST=DIGEST, DIGEST_NVIDIA=NVIDIA_DIGEST)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"::error::{IMAGE_NVIDIA}:stable is {OTHER_DIGEST}", result.stdout)

    def test_bad_inputs_move_nothing(self):
        result, calls, _ = self.run_step(ROLLBACK, self.NAME, {"tags": {}, "nvidia_tags": {}},
                                         SHA=SHA, DIGEST="sha256:short", DIGEST_NVIDIA=NVIDIA_DIGEST)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(calls, [])


class SelectTests(StepTests):
    NAME = "Select the candidate build"
    RUNS = [{"id": 3, "sha": "c" * 40}, {"id": 2, "sha": SHA}, {"id": 1, "sha": OLD_SHA}]

    def select(self, target="", signed_runs=(2, 1), compare=None):
        scenario = {"tags": {}, "runs": self.RUNS, "signed_runs": list(signed_runs),
                    "compare": compare or {f"{SHA}...testing": "ahead",
                                           f"{OLD_SHA}...testing": "ahead"}}
        return self.run_step(PROMOTE, self.NAME, scenario, TARGET_SHA=target, GH_TOKEN="x")

    def test_newest_signed_run_wins(self):
        result, _, output = self.select()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output, f"sha={SHA}\n")

    def test_target_sha_selects_its_run(self):
        result, _, output = self.select(target=OLD_SHA)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output, f"sha={OLD_SHA}\n")

    def test_unsigned_or_off_testing_candidates_are_refused(self):
        result, _, output = self.select(signed_runs=())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(output, "")
        result, _, output = self.select(compare={f"{SHA}...testing": "diverged"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not on testing", result.stdout)
        result, calls, _ = self.select(target="HEAD")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(calls, [])


class BackwardsTests(StepTests):
    NAME = "Refuse to move stable backwards"

    def check(self, compare, stable=(DIGEST, OLD_SHA), nvidia_stable=(NVIDIA_DIGEST, OLD_SHA)):
        tags = {"stable": list(stable)} if stable else {}
        nvidia_tags = {"stable": list(nvidia_stable)} if nvidia_stable else {}
        return self.run_step(PROMOTE, self.NAME,
                             {"tags": tags, "nvidia_tags": nvidia_tags,
                              "compare": {f"{OLD_SHA}...{SHA}": compare}},
                             SHA=SHA, GH_TOKEN="x")

    def test_forward_or_first_promotion_passes(self):
        for compare in ("ahead", "identical"):
            self.assertEqual(self.check(compare)[0].returncode, 0)
        self.assertEqual(self.check("ahead", nvidia_stable=None)[0].returncode, 0)
        self.assertEqual(self.check("diverged", stable=None, nvidia_stable=None)[0].returncode, 0)

    def test_older_candidate_or_unlabelled_stable_fails(self):
        for compare in ("behind", "diverged"):
            result = self.check(compare)[0]
            self.assertEqual(result.returncode, 1)
            self.assertIn("Use rollback-stable.yml", result.stdout)
        self.assertEqual(self.check("ahead", stable=(DIGEST, ""))[0].returncode, 1)
        self.assertEqual(self.check("ahead", nvidia_stable=(NVIDIA_DIGEST, ""))[0].returncode, 1)


class WorkflowContractTests(unittest.TestCase):
    def test_dispatch_only_dry_run_by_default_and_one_concurrency_group(self):
        for workflow in (PROMOTE, ROLLBACK):
            text = workflow.read_text()
            triggers = text.split("\npermissions:", 1)[0]
            self.assertIn("\n  workflow_dispatch:", triggers)
            self.assertNotIn("\n  schedule:", triggers)
            self.assertNotIn("\n  push:", triggers)
            self.assertIn("      dry_run:\n", triggers)
            self.assertIn("        type: boolean\n        default: true\n", triggers)
            self.assertIn("\nconcurrency:\n  group: ohio-stable-release\n  cancel-in-progress: false\n",
                          text)
            self.assertIn("    if: ${{ !inputs.dry_run }}\n", text)
            self.assertNotIn("actions/checkout", text)
            self.assertEqual(text.count("packages: write"), 1)

    def test_promote_gates_and_stable_isos_cover_both_variants_in_lockstep(self):
        text = PROMOTE.read_text()
        self.assertIn("needs: [candidate, iso, iso-nvidia, plain, plain-nvidia, luks, luks-nvidia]", text)
        for job in ("iso-nvidia:", "plain-nvidia:", "luks-nvidia:", "stable-iso-nvidia:"):
            self.assertIn(f"\n  {job}\n", text)
        self.assertIn("payload_ref: ghcr.io/tuna-os/ohio-nvidia@${{ needs.candidate.outputs.digest_nvidia }}", text)

    def test_security_policy_names_ohio_and_its_signing_identities(self):
        # The policy came from Dakota and sent reports and signature checks to
        # projectbluefin, whose image and workflows Ohio does not publish.
        policy = (ROOT / "SECURITY.md").read_text()
        for dakota in ("ghcr.io/projectbluefin", "projectbluefin/dakota/.github/workflows",
                       "bluefin@projectbluefin.io"):
            self.assertNotIn(dakota, policy)
        self.assertIn("https://github.com/tuna-os/ohio/security/advisories/new", policy)
        self.assertIn(f"--certificate-identity {IDENTITY} \\\n  {IMAGE}:stable", policy)
        iso_identity = IDENTITY.replace("build-ohio.yml", "build-iso.yml")
        self.assertIn(f"--certificate-identity {iso_identity} ", policy)
        self.assertIn("build-iso.yml@${{ github.ref }}", BUILD_ISO.read_text())


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash are required")
class GateCheckoutTests(unittest.TestCase):
    """A candidate soaks while testing moves on, so its gates run its own proofs."""

    def test_an_older_candidate_is_gated_with_its_own_proofs(self):
        with tempfile.TemporaryDirectory() as directory:
            def git(*args):
                return subprocess.run(
                    ["git", "-C", directory, "-c", "user.name=t", "-c", "user.email=t@t",
                     "-c", "commit.gpgsign=false", *args],
                    check=True, capture_output=True, text=True).stdout.strip()

            def commit(proof):
                Path(directory, "proof.sh").write_text(proof)
                git("add", "proof.sh")
                git("commit", "-qm", "proof")
                return git("rev-parse", "HEAD")

            git("init", "-q")
            candidate = commit("true\n")
            head = commit("false # requires a feature the candidate predates\n")
            promote = PROMOTE.read_text()
            for job, workflow in (("plain", PLAIN_E2E), ("plain-nvidia", PLAIN_E2E),
                                  ("luks", LUKS_E2E), ("luks-nvidia", LUKS_E2E)):
                with self.subTest(job=job):
                    call = promote.split(f"\n  {job}:\n", 1)[1].split("\n\n", 1)[0]
                    gate = workflow.read_text().split(f"\n  {job.split('-')[0]}-e2e:\n", 1)[1]
                    checkout = gate.split("      - name: Checkout\n", 1)[1].split("\n\n", 1)[0]
                    passed = "candidate_sha: ${{ needs.candidate.outputs.sha }}" in call
                    used = "ref: ${{ inputs.candidate_sha }}" in checkout
                    git("checkout", "-q", candidate if passed and used else head)
                    self.assertEqual(
                        subprocess.run(["bash", "proof.sh"], cwd=directory).returncode, 0,
                        f"{job} runs testing head's proofs against an older candidate")


class LuksPromptWait(unittest.TestCase):
    """The LUKS gate answers the prompt later than systemd's 90 s default (#491)."""

    def test_the_luks_test_step_waits_past_the_device_timeout(self):
        step = LUKS_E2E.read_text().split("        id: luks_test\n", 1)[1].split("\n\n", 1)[0]
        wait = re.search(r"(?m)^          LUKS_PROMPT_WAIT: '(\d+)'$", step)
        self.assertIsNotNone(wait, "the LUKS test step sets no LUKS_PROMPT_WAIT")
        self.assertGreater(int(wait.group(1)), 90)


def upload_artifact_names(text):
    """Return each upload-artifact step's ``name:`` value (line-based, no regex)."""
    lines = text.splitlines()
    names = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if not stripped.startswith("uses: actions/upload-artifact@"):
            continue
        key_indent = len(line) - len(line.lstrip())
        if line.lstrip().startswith("- "):
            key_indent += 2
        for following in lines[index + 1:]:
            body = following.strip()
            if not body:
                continue
            indent = len(following) - len(following.lstrip())
            if body.startswith("- ") or indent < key_indent:
                break
            if body.startswith("name:"):
                names.append(body[len("name:"):].strip())
                break
    return names


def run_step_script(workflow, name, **env):
    script = step_script(workflow.read_text(), name)
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "output"
        output.touch()
        full_env = dict(os.environ, **env, GITHUB_OUTPUT=str(output))
        result = subprocess.run(["bash", "-euo", "pipefail", "-c", script],
                                cwd=directory, env=full_env,
                                capture_output=True, text=True, timeout=30)
        parsed = dict(line.split("=", 1) for line in output.read_text().splitlines() if "=" in line)
        return result, parsed


@unittest.skipUnless(shutil.which("bash"), "bash is required to exercise workflow steps")
class VariantArtifactTests(unittest.TestCase):
    def test_promote_stable_build_iso_calls_do_not_collide_on_artifacts(self):
        promote_text = PROMOTE.read_text()
        iso_text = BUILD_ISO.read_text()
        templates = upload_artifact_names(iso_text)
        self.assertEqual(len(templates), 5, templates)
        self.assertIn("${{ inputs.release_channel || 'testing' }}", iso_text)
        self.assertIn("${{ inputs.payload_ref }}", iso_text)

        calls = [
            ("iso", f"{IMAGE}@{DIGEST}", "", "true", "ohio", "gate"),
            ("iso-nvidia", f"{IMAGE_NVIDIA}@{NVIDIA_DIGEST}", "", "true", "ohio-nvidia", "gate"),
            ("stable-iso", f"{IMAGE}@{DIGEST}", "stable", "false", "ohio", "stable"),
            ("stable-iso-nvidia", f"{IMAGE_NVIDIA}@{NVIDIA_DIGEST}", "stable", "false", "ohio-nvidia", "stable"),
        ]
        # Pin caller wiring in promote-stable.yml for all 4 build-iso.yml calls.
        for job, ref, channel, skip_upload, *_ in calls:
            block = promote_text.split(f"\n  {job}:\n", 1)[1].split("\n\n", 1)[0]
            expected_ref = ("ghcr.io/tuna-os/ohio@${{ needs.candidate.outputs.digest }}"
                            if "nvidia" not in job
                            else "ghcr.io/tuna-os/ohio-nvidia@${{ needs.candidate.outputs.digest_nvidia }}")
            self.assertIn(f"payload_ref: {expected_ref}", block, job)
            self.assertIn(f"skip_upload: {skip_upload}", block, job)
            if channel:
                self.assertIn(f"release_channel: {channel}", block, job)
            else:
                self.assertNotIn("release_channel:", block, job)

        uploaded = []
        for job, ref, channel, skip_upload, product, expected_channel in calls:
            with self.subTest(job=job):
                result, outputs = run_step_script(
                    BUILD_ISO, "Compute ISO name",
                    HEAD_SHA=SHA,
                    INPUT_PAYLOAD_REF=ref,
                    INPUT_RELEASE_CHANNEL=channel,
                    INPUT_SKIP_UPLOAD=skip_upload,
                    RUN_ID="123456",
                    RUN_ATTEMPT="1",
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(outputs["product"], product)
                self.assertEqual(outputs.get("channel"), expected_channel)
                self.assertIn(f"{product}-live-{expected_channel}-", outputs["dated"])
                for tmpl in templates:
                    name = tmpl.strip()
                    for key, val in outputs.items():
                        name = name.replace(f"${{{{ steps.iso.outputs.{key} }}}}", val)
                    self.assertNotIn("${{", name, f"unresolved template in {tmpl}: {name}")
                    uploaded.append((job, name))

        names = [name for _, name in uploaded]
        self.assertEqual(len(names), len(set(names)), f"duplicate artifact names across promote-stable: {uploaded}")

        # Standalone testing build (workflow_run / push on testing) defaults to channel=testing.
        result, outputs = run_step_script(
            BUILD_ISO, "Compute ISO name",
            HEAD_SHA=SHA,
            INPUT_PAYLOAD_REF="",
            INPUT_RELEASE_CHANNEL="",
            INPUT_SKIP_UPLOAD="",
            RUN_ID="123456",
            RUN_ATTEMPT="1",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(outputs["product"], "ohio")
        self.assertEqual(outputs.get("channel"), "testing")

    def test_install_workflows_separate_ohio_and_nvidia_variants(self):
        cases = [
            ("", ""),
            (f"{IMAGE}:testing", ""),
            (f"{IMAGE}@{DIGEST}", ""),
            (f"{IMAGE_NVIDIA}:testing", "-nvidia"),
            (f"{IMAGE_NVIDIA}@{NVIDIA_DIGEST}", "-nvidia"),
            (IMAGE_NVIDIA, "-nvidia"),
            (f"{IMAGE_NVIDIA}x:testing", ""),
        ]
        for workflow, expected_artifacts, screenshot_var in (
            (PLAIN_E2E, 9, "PATH_IN_REPO"),
            (LUKS_E2E, 2, "path_in_repo"),
        ):
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                self.assertIn("${{ inputs.payload_ref }}", text.split("\nconcurrency:\n", 1)[1].split("\n\n", 1)[0])
                for ref, expected_suffix in cases:
                    result, outputs = run_step_script(workflow, "Determine variant", PAYLOAD_REF=ref)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(outputs.get("suffix"), expected_suffix, (workflow.name, ref))

                templates = [t for t in upload_artifact_names(text) if "matrix.installer_channel" in t]
                self.assertEqual(len(templates), expected_artifacts, (workflow.name, templates))
                base_names = [t.replace("${{ matrix.installer_channel }}", "stable").replace("${{ steps.variant.outputs.suffix }}", "") for t in templates]
                nvidia_names = [t.replace("${{ matrix.installer_channel }}", "stable").replace("${{ steps.variant.outputs.suffix }}", "-nvidia") for t in templates]
                for tmpl in templates:
                    self.assertIn("${{ steps.variant.outputs.suffix }}", tmpl, workflow.name)
                self.assertEqual(len(set(base_names + nvidia_names)), 2 * expected_artifacts)

                screenshot_lines = [line for line in text.splitlines() if f"{screenshot_var}=" in line]
                self.assertEqual(len(screenshot_lines), 1, workflow.name)
                self.assertIn("${INSTALLER_CHANNEL}${VARIANT_SUFFIX}", screenshot_lines[0], workflow.name)
                self.assertIn("VARIANT_SUFFIX: ${{ steps.variant.outputs.suffix }}", text, workflow.name)
                self.assertIn("INSTALLER_CHANNEL: ${{ matrix.installer_channel }}", text, workflow.name)


if __name__ == "__main__":
    unittest.main()
