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
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/common/0007-policy-tuna-os-ohio-sigstore.patch"
ELEMENT = ROOT / "elements/bluefin/common.bst"
SIGNING = ROOT / "files/tuna/signing"
WORKFLOW = ROOT / ".github/workflows/build-ohio.yml"
OS_RELEASE = ROOT / "include/os-release.yml"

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
