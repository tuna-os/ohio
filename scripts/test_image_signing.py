#!/usr/bin/env python3
"""Installed Ohio checks who signed its updates (tuna-os/ohio#25).

policy.json gets a sigstoreSigned scope for ghcr.io/tuna-os/ohio and
ghcr.io/tuna-os/ohio-nvidia (patches/common/0007-policy-tuna-os-ohio-sigstore.patch),
the image ships the key and registries.d entry from files/tuna/signing, and
sign_final signs with the matching private key. The update test models the
first update: a machine booted from an image without the scope (the policy
that decides the pull) moving to an image with it, and every update after that.
"""

from pathlib import Path
import json
import os
import pty
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/common/0007-policy-tuna-os-ohio-sigstore.patch"
ELEMENT = ROOT / "elements/bluefin/common.bst"
SIGNING = ROOT / "files/tuna/signing"
WORKFLOW = ROOT / ".github/workflows/build-ohio.yml"
OS_RELEASE = ROOT / "include/os-release.yml"
SYSTEM_JUST = ROOT / "files/just-overrides/system.just"

SCOPE = "ghcr.io/tuna-os/ohio"
SCOPE_NVIDIA = "ghcr.io/tuna-os/ohio-nvidia"
KEY_PATH = "/usr/lib/pki/containers/tuna-os.pub"
UPDATE_REPO = "ghcr.io/tuna-os/ohio"
UPDATE_REPO_NVIDIA = "ghcr.io/tuna-os/ohio-nvidia"
ACCEPT = [{"type": "insecureAcceptAnything"}]


def added_scope() -> dict:
    """The JSON object the patch adds under transports.docker."""
    added = [line[1:] for line in PATCH.read_text().splitlines()
             if line.startswith("+") and not line.startswith("+++")]
    return json.loads("{" + "\n".join(added).rstrip().rstrip(",") + "}")


def requirements(docker_scopes: dict, repo: str) -> list:
    """containers-policy.json(5): the most specific docker scope wins."""
    parts = repo.split("/")
    for n in range(len(parts), 0, -1):
        scope = "/".join(parts[:n])
        if scope in docker_scopes:
            return docker_scopes[scope]
    return docker_scopes[""]


def accepts_unsigned(reqs: list) -> bool:
    return all(r["type"] == "insecureAcceptAnything" for r in reqs)


class PolicyScopeTests(unittest.TestCase):
    def test_the_patch_says_where_it_stands_upstream(self) -> None:
        self.assertRegex(PATCH.read_text(), r"^Upstream-Status: Inappropriate ")

    def test_the_scope_requires_ohios_key(self) -> None:
        scope = added_scope()
        self.assertEqual(list(scope), [SCOPE, SCOPE_NVIDIA])
        for repo in (SCOPE, SCOPE_NVIDIA):
            self.assertEqual(scope[repo], [{
                "type": "sigstoreSigned",
                "keyPath": KEY_PATH,
                "signedIdentity": {"type": "matchRepository"},
            }])

    def test_the_scope_lands_in_the_docker_transport_beside_the_default(self) -> None:
        text = PATCH.read_text()
        self.assertIn('+++ b/system_files/shared/etc/containers/policy.json', text)
        context = [line.strip() for line in text.splitlines() if line.startswith(" ")]
        self.assertIn('"": [', context)
        self.assertIn('"type": "insecureAcceptAnything"', context)

    def test_common_applies_the_patch_after_the_red_hat_one(self) -> None:
        element = ELEMENT.read_text()
        first = element.index("path: patches/common/0004-policy-drop-redhat-gpg-entries.patch")
        ours = element.index("path: patches/common/0007-policy-tuna-os-ohio-sigstore.patch")
        self.assertLess(first, ours)

    def test_the_update_ref_falls_under_the_scope(self) -> None:
        # IMAGE_REF is built from the image tunaos.toml names (branding.env's
        # SIBLING_IMAGE); the scope has to cover the repo it resolves to.
        self.assertIn('IMAGE_REF="ostree-image-signed:docker://${SIBLING_IMAGE%/*}/${IMAGE_NAME}"',
                      OS_RELEASE.read_text())
        self.assertIn("os-release-repo: ohio\n", (ROOT / "elements/oci/os-release.bst").read_text())
        nvidia_os_release = (ROOT / "elements/bluefin-nvidia/os-release.bst").read_text()
        self.assertIn("os-release-repo: ohio-nvidia\n", nvidia_os_release)
        self.assertIn("os-release-repo: ohio-nvidia-gaming\n", nvidia_os_release)
        self.assertIn("image-repo: ohio-nvidia\n",
                      (ROOT / "elements/oci/bluefin-nvidia-base.bst").read_text())
        branding = (ROOT / "files/branding/generated/branding.env").read_text()
        self.assertIn(f"SIBLING_IMAGE={UPDATE_REPO}\n", branding)
        self.assertEqual(requirements({"": ACCEPT, **added_scope()}, UPDATE_REPO), added_scope()[SCOPE])
        # The NVIDIA image resolves to its own repo, so it needs its own
        # scope; the base scope must not silently cover it.
        self.assertEqual(requirements({"": ACCEPT, **added_scope()}, UPDATE_REPO_NVIDIA),
                         added_scope()[SCOPE_NVIDIA])


class ShippedFilesTests(unittest.TestCase):
    def test_common_installs_the_key_and_registries_entry(self) -> None:
        element = ELEMENT.read_text()
        self.assertIn("- kind: local\n  path: files/tuna/signing\n  directory: ohio-signing\n", element)
        self.assertIn('install -Dm644 ohio-signing/tuna-os.pub "%{install-root}%{prefix}/lib/pki/containers/tuna-os.pub"',
                      element)
        self.assertIn('install -Dm644 ohio-signing/tuna-os.yaml "%{install-root}%{sysconfdir}/containers/registries.d/tuna-os.yaml"',
                      element)

    def test_registries_d_reads_sigstore_attachments_for_the_scope(self) -> None:
        lines = [line for line in (SIGNING / "tuna-os.yaml").read_text().splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual(lines, ["docker:", f"  {SCOPE}:", "    use-sigstore-attachments: true",
                                 f"  {SCOPE_NVIDIA}:", "    use-sigstore-attachments: true"])

    def test_the_public_key_is_a_real_key(self) -> None:
        # Fails while files/tuna/signing/tuna-os.pub is the placeholder: a
        # policy entry pointing at a wrong key stops updates on every machine.
        key = (SIGNING / "tuna-os.pub").read_text()
        self.assertRegex(key, r"\A-----BEGIN PUBLIC KEY-----\n[A-Za-z0-9+/=\n]+-----END PUBLIC KEY-----\n\Z",
                         "files/tuna/signing/tuna-os.pub is not a cosign public key yet")

    def test_sign_final_signs_with_the_key_systems_hold(self) -> None:
        workflow = WORKFLOW.read_text()
        sign_final = workflow[workflow.index("\n  sign_final:"):]
        self.assertIn("cosign sign --yes --key env://COSIGN_PRIVATE_KEY", sign_final)
        # containers/image reads the sha256-<digest>.sig attachment, not a bundle.
        self.assertIn("--new-bundle-format=false", sign_final)
        # The check reads that attachment too: a keyless bundle pushed by the
        # step before must not hide it (run 47675363937).
        self.assertIn(
            'cosign verify --key files/tuna/signing/tuna-os.pub --new-bundle-format=false "$ref"', sign_final
        )


class SecureBootKeyTests(unittest.TestCase):
    """build_final holds the Secure Boot key on testing only, and exports what it signed."""

    ON_TESTING = "github.ref == 'refs/heads/testing'"

    def build_final(self) -> str:
        workflow = WORKFLOW.read_text()
        return workflow[workflow.index("\n  build_final:"):workflow.index("\n  sign_final:")]

    def step(self, name: str) -> str:
        job = self.build_final()
        start = job.index(f"      - name: {name}\n")
        end = job.find("\n      - ", start + 1)
        return job[start:end if end != -1 else len(job)]

    def test_the_key_comes_from_an_environment_only_testing_may_use(self) -> None:
        # A branch can edit its own copy of this file, so the ref conditions
        # below are not enough: GitHub refuses the secure-boot environment,
        # and with it the secret, to any ref but testing.
        self.assertRegex(
            self.build_final(),
            r"\n    environment: \$\{\{ github\.ref == 'refs/heads/testing' && 'secure-boot' \|\| '[a-z-]+' \}\}\n",
        )

    def test_only_testing_writes_the_key_and_signs(self) -> None:
        for name in ("Write Secure Boot signing key", "Sign the Secure Boot chain"):
            self.assertIn(f"        if: {self.ON_TESTING}\n", self.step(name), name)

    def test_the_export_asks_for_the_images_the_build_step_made(self) -> None:
        signing = re.compile(r"^          BUILD_SECURE_BOOT_SIGNING: (.+)$", re.M)
        built = signing.search(self.step("Build the images"))
        exported = signing.search(self.step("Export the OCI images"))
        self.assertIsNotNone(built)
        self.assertIsNotNone(exported, "just export would check out the unsigned images")
        self.assertEqual(built[1], exported[1])


# Stands in for gum, sudo and systemctl. gum answers from $ANSWERS (one line
# per question: the start of the option to choose, or yes/no for confirm) and
# records what it offered; sudo and systemctl record their arguments.
STUB = r"""
import json, os, sys
root = os.path.dirname(os.path.abspath(sys.argv[0]))
tool, args = os.path.basename(sys.argv[0]), sys.argv[1:]
with open(os.path.join(root, "calls.jsonl"), "a") as log:
    log.write(json.dumps([tool] + args) + "\n")
if tool != "gum":
    sys.exit(0)
answers = os.path.join(root, "answers")
lines = open(answers).read().splitlines()
answer, rest = lines[0], lines[1:]
open(answers, "w").write("".join(line + "\n" for line in rest))
if args[0] == "confirm":
    sys.exit(0 if answer == "yes" else 1)
options = [a for a in args[1:] if not a.startswith("--")]
print(next(o for o in options if o.startswith(answer)))
"""


class StreamSwitcherTests(unittest.TestCase):
    """`ujust rebase-helper` only moves a machine between Ohio's streams.

    A ref outside the ghcr.io/tuna-os/ohio scope falls to the policy's ""
    default, which checks no signature, so the helper must never hand one
    to bootc (tuna-os/ohio#194). The recipe runs as written, on a terminal,
    with stand-ins for gum, sudo and systemctl.
    """

    BOOTED = "/run/ublue-os/booted-image"

    def recipe(self) -> str:
        lines = SYSTEM_JUST.read_text().splitlines()
        start = lines.index("rebase-helper:") + 1
        body = []
        for line in lines[start:]:
            if line.strip() and not line.startswith("    "):
                break
            body.append(line[4:])
        script = "\n".join(body) + "\n"
        # No just interpolation, so bash runs what just would run.
        self.assertNotIn("{{", script)
        return script

    def run_helper(self, booted: str, answers: list) -> tuple:
        """Returns (exit status, calls, terminal output)."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for tool in ("gum", "sudo", "systemctl"):
                stub = root / tool
                stub.write_text(f"#!{sys.executable}\n" + STUB)
                stub.chmod(0o700)
            (root / "answers").write_text("".join(a + "\n" for a in answers))
            (root / "calls.jsonl").write_text("")
            script = self.recipe()
            # The only change to the recipe: where it reads the booted ref.
            self.assertEqual(script.count(self.BOOTED), 2)
            if booted:
                (root / "booted-image").write_text(booted + "\n")
            (root / "helper").write_text(script.replace(self.BOOTED, str(root / "booted-image")))
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"])
            master, slave = pty.openpty()
            try:
                result = subprocess.run(["bash", str(root / "helper")], cwd=root, env=env,
                                        stdin=slave, stdout=slave, stderr=slave, timeout=60)
                os.set_blocking(master, False)
                try:
                    output = os.read(master, 1 << 16).decode()
                except BlockingIOError:
                    output = ""
            finally:
                os.close(master)
                os.close(slave)
            calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
        return result.returncode, calls, output

    @staticmethod
    def switches(calls: list) -> list:
        return [call[3] for call in calls if call[:3] == ["sudo", "bootc", "switch"]]

    @staticmethod
    def offered(calls: list, header: str) -> list:
        for call in calls:
            if call[:2] == ["gum", "choose"] and f"--header={header}" in call:
                return [a for a in call[2:] if not a.startswith("--")]
        return []

    def assert_checked_by_ohios_key(self, ref: str) -> None:
        repo, _, tag = ref.rpartition(":")
        self.assertIn(tag, ("stable", "testing"), ref)
        self.assertIn(repo, (SCOPE, SCOPE_NVIDIA), ref)
        reqs = requirements({"": ACCEPT, **added_scope()}, repo)
        self.assertEqual(reqs, added_scope()[repo], f"{ref} is outside the signed scope")

    def test_an_ohio_machine_switches_to_another_ohio_stream(self) -> None:
        status, calls, output = self.run_helper(
            "ghcr.io/tuna-os/ohio:stable", ["Switch stream", "testing", "yes", "no"])
        self.assertEqual(status, 0, output)
        self.assertEqual(self.switches(calls), ["ghcr.io/tuna-os/ohio:testing"])
        self.assertRegex(output, r"Current image: ghcr\.io/tuna-os/ohio:stable\r?\n")

    def test_an_ohio_nvidia_machine_switches_within_ohio_nvidia_streams(self) -> None:
        for booted, target, expected in (
            ("ghcr.io/tuna-os/ohio-nvidia:stable", "testing", "ghcr.io/tuna-os/ohio-nvidia:testing"),
            ("ghcr.io/tuna-os/ohio-nvidia:testing", "stable", "ghcr.io/tuna-os/ohio-nvidia:stable"),
            ("ghcr.io/tuna-os/ohio-nvidia:branch-fix", "stable", "ghcr.io/tuna-os/ohio-nvidia:stable"),
        ):
            with self.subTest(booted=booted, target=target):
                status, calls, output = self.run_helper(booted, ["Switch stream", target, "yes", "no"])
                self.assertEqual(status, 0, output)
                targets = self.switches(calls)
                self.assertEqual(targets, [expected])
                self.assert_checked_by_ohios_key(targets[0])

    def test_every_stream_on_offer_is_one_the_policy_checks(self) -> None:
        # From a ref the helper does not know (a branch image, another
        # project's image), so no stream is "already" the current one.
        for booted in ("ghcr.io/tuna-os/ohio:branch-fix", "ghcr.io/projectbluefin/dakota:stable", ""):
            _, calls, _ = self.run_helper(booted, ["Switch stream", "stable", "no"])
            streams = self.offered(calls, "Choose a stream")
            self.assertEqual([s.split(":")[0] for s in streams], ["stable", "testing"])
            for stream in streams:
                with self.subTest(booted=booted, stream=stream):
                    status, calls, output = self.run_helper(
                        booted, ["Switch stream", stream, "yes", "no"])
                    self.assertEqual(status, 0, output)
                    targets = self.switches(calls)
                    self.assertEqual(len(targets), 1, output)
                    self.assert_checked_by_ohios_key(targets[0])

    def test_the_menu_offers_streams_and_rollback_only(self) -> None:
        _, calls, _ = self.run_helper("ghcr.io/tuna-os/ohio:stable", ["Cancel"])
        self.assertEqual(self.offered(calls, "What would you like to do?"),
                         ["Switch stream", "Roll back to the previous deployment", "Cancel"])
        self.assertEqual(self.switches(calls), [])

    def test_the_current_stream_and_a_declined_question_change_nothing(self) -> None:
        for answers in (["Switch stream", "stable"], ["Switch stream", "testing", "no"]):
            status, calls, output = self.run_helper("ghcr.io/tuna-os/ohio:stable", answers)
            self.assertEqual(status, 0, output)
            self.assertEqual([c for c in calls if c[0] == "sudo"], [], answers)

    def test_rollback_still_rolls_back(self) -> None:
        status, calls, output = self.run_helper(
            "ghcr.io/tuna-os/ohio:stable", ["Roll back", "yes", "no"])
        self.assertEqual(status, 0, output)
        self.assertEqual([c for c in calls if c[0] == "sudo"], [["sudo", "bootc", "rollback"]])


class UpdateTests(unittest.TestCase):
    """An image without the scope updating to one with it, and after."""

    def setUp(self) -> None:
        # Before: ghcr.io/tuna-os/ohio has no scope and falls to "" (#25).
        self.old = {"": ACCEPT, "ghcr.io/ublue-os": [{"type": "sigstoreSigned"}]}
        self.new = {**self.old, **added_scope()}

    def test_the_first_update_is_decided_by_the_booted_policy(self) -> None:
        # bootc reads the booted /etc/containers/policy.json, which does not
        # know the key yet, so the move to the policy image is not blocked.
        self.assertTrue(accepts_unsigned(requirements(self.old, UPDATE_REPO)))

    def test_updates_after_that_need_ohios_signature(self) -> None:
        reqs = requirements(self.new, UPDATE_REPO)
        self.assertFalse(accepts_unsigned(reqs))
        self.assertEqual({r["type"] for r in reqs}, {"sigstoreSigned"})
        self.assertEqual({r["keyPath"] for r in reqs}, {KEY_PATH})

    def test_nvidia_updates_after_that_need_ohios_signature(self) -> None:
        reqs = requirements(self.new, UPDATE_REPO_NVIDIA)
        self.assertFalse(accepts_unsigned(reqs))
        self.assertEqual({r["type"] for r in reqs}, {"sigstoreSigned"})
        self.assertEqual({r["keyPath"] for r in reqs}, {KEY_PATH})

    def test_the_key_lives_in_usr_so_an_update_always_replaces_it(self) -> None:
        # /usr comes from the new image; /etc gets a three-way merge.
        self.assertTrue(KEY_PATH.startswith("/usr/"))

    def test_other_registries_keep_their_policy(self) -> None:
        for repo in ("ghcr.io/ublue-os/bluefin", "quay.io/fedora/fedora", "ghcr.io/tuna-os/other"):
            self.assertEqual(requirements(self.old, repo), requirements(self.new, repo), repo)


if __name__ == "__main__":
    unittest.main()
