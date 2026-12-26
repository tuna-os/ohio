#!/usr/bin/env python3
"""Tests for the decisions in scripts/pr_test.py and scripts/live_iso.py.

Nothing here touches a registry, a bucket, a VM or BuildStream.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from scripts import live_iso, pr_test

DIGEST = "sha256:" + "a" * 64
IMAGE = "ghcr.io/projectbluefin/dakota"
BST_CI_REVISION = "58289b7c7db53a46039c4f3abd9ee483be69b5b2"
ROOT = Path(__file__).resolve().parents[1]
BUILD_WORKFLOW = ROOT / ".github" / "workflows" / "build-ohio.yml"


class IsoChanged(unittest.TestCase):
    def test_iso_sources_count(self) -> None:
        for path in ("elements/iso/live.bst", "files/live-iso/build.py", "patches/btrfs-progs/0001-x.patch",
                     "scripts/iso_smoke_boot.py", "scripts/live_iso.py", "scripts/pr_test.py",
                     "scripts/iso_install_test.py", "scripts/iso_install_guest.py"):
            self.assertTrue(pr_test.iso_changed(["README.md", path]), path)

    def test_other_changes_do_not(self) -> None:
        self.assertFalse(pr_test.iso_changed(["elements/oci/bluefin.bst", "docs/live-iso.md",
                                              "scripts/iso_smoke_boot.py.orig", "x/elements/iso/a", ""]))


class BuildWorkflowRegression(unittest.TestCase):
    def test_bst_ci_workflows_use_the_reviewed_revision(self) -> None:
        workflows = ROOT / ".github" / "workflows"
        references = [
            revision
            for path in workflows.glob("*.yml")
            for revision in re.findall(
                r"^\s*uses:\s+tuna-os/bst-ci/[^@\s]+@([^\s#]+)",
                path.read_text(),
                re.MULTILINE,
            )
        ]
        self.assertTrue(references)
        self.assertEqual(set(references), {BST_CI_REVISION})

    def test_other_bst_ci_pins_use_the_reviewed_revision(self) -> None:
        for path, pattern in (
            (".github/workflows/test.yml", r"(?m)^  BST_CI_REF: (\S+)$"),
            ("scripts/cas-restore-stream.sh", r"(?m)^BST_CI_COMMIT=(\S+)$"),
        ):
            self.assertEqual(re.findall(pattern, (ROOT / path).read_text()), [BST_CI_REVISION], path)

    def test_prune_input_is_off_by_default(self) -> None:
        dispatch = re.search(r"(?ms)^  workflow_dispatch:\n(.*?)^\S", BUILD_WORKFLOW.read_text())
        self.assertIsNotNone(dispatch)
        declared = re.search(r"(?m)^      prune_public_cached:\n((?:        .*\n)+)", dispatch[1])
        self.assertIsNotNone(declared, "build-ohio.yml has no prune_public_cached dispatch input")
        self.assertRegex(declared[1], r"(?m)^        type: boolean$")
        self.assertRegex(declared[1], r"(?m)^        default: false$")

    def test_both_invocations_pass_the_prune_input(self) -> None:
        _, jobs = BUILD_WORKFLOW.read_text().split("\njobs:\n")
        # [preamble, name, body, name, body, ...]
        parts = re.split(r"(?m)^  ([\w-]+):$", jobs)
        passed = {
            name: values
            for name, body in zip(parts[1::2], parts[2::2])
            if (values := re.findall(r"(?m)^\s*prune_public_cached\s*:\s*(.*?)\s*$", body))
        }
        # The schedule has no inputs, so the expression is false there.
        # Both, because build_final restores both CAS sets into one cache: an
        # unpruned one would bring back the shared blobs the other left out.
        value = ["${{ inputs.prune_public_cached || false }}"]
        self.assertEqual(passed, {"multirunner": value, "multirunner-nvidia": value})


@unittest.skipUnless(shutil.which("jq"), "the restore step needs jq")
class RestoreTags(unittest.TestCase):
    """Runs build_final's restore step with a stub for cas-restore-stream.sh."""

    BASE = "ghcr.io/tuna-os/ohio/cache-ohio"
    NVIDIA = "ghcr.io/tuna-os/ohio/cache-ohio-nvidia"

    def restore(self, present: tuple[str, ...] = (), **env: str) -> tuple[list[str], str]:
        """Return the refs the step tried, in order, and its output."""
        step = re.search(
            r"(?ms)^      - name: Restore the core and chunk CAS\n.*?^        run: \|\n(.*?)^(?=      \S)",
            BUILD_WORKFLOW.read_text(),
        )
        self.assertIsNotNone(step)
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "scripts" / "cas-restore-stream.sh"
            stub.parent.mkdir()
            stub.write_text('#!/bin/sh\necho "$1" >> tried\ngrep -qxF "$1" present\n')
            stub.chmod(0o755)
            (Path(tmp) / "present").write_text("".join(f"{ref}\n" for ref in present))
            (Path(tmp) / "tried").touch()
            done = subprocess.run(
                ["bash", "-e", "-c", textwrap.dedent(step[1])],
                cwd=tmp, text=True, capture_output=True, check=True,
                env={
                    "PATH": os.environ["PATH"], "HOME": tmp, "GITHUB_REPOSITORY": "tuna-os/Ohio",
                    "IMAGE_NAME": "ohio", "NVIDIA_IMAGE_NAME": "ohio-nvidia",
                    "COMPLETE_BASE": "", "COMPLETE_NVIDIA": "true",
                    "MATRIX_KEYS": '["c0"]', "CACHE_KEYS": '{"c0": "k0"}',
                    "CORE_TAG": "latest", "CACHE_TAG": "latest",
                    "MATRIX_KEYS_NVIDIA": '["n0"]', "CACHE_KEYS_NVIDIA": '{"n0": "m0"}',
                    "CORE_TAG_NVIDIA": "latest", "CACHE_TAG_NVIDIA": "latest",
                    **env,
                },
            )
            return (Path(tmp) / "tried").read_text().split(), done.stdout

    def test_default_branch_tries_the_exact_key_then_latest(self) -> None:
        tried, output = self.restore()
        self.assertEqual(tried, [f"{self.BASE}-core:latest", f"{self.BASE}-c0:k0", f"{self.BASE}-c0:latest"])
        self.assertIn("::warning::core CAS unavailable for base", output)
        self.assertIn("::warning::no CAS for base c0", output)

    def test_chunk_without_a_key_uses_the_rolling_tags(self) -> None:
        self.assertEqual(self.restore(CACHE_KEYS="{}")[0], [f"{self.BASE}-core:latest", f"{self.BASE}-c0:latest"])
        self.assertEqual(self.restore(CACHE_KEYS="{}", CACHE_TAG="ref-1")[0], [
            f"{self.BASE}-core:ref-1", f"{self.BASE}-core:latest",
            f"{self.BASE}-c0:ref-1", f"{self.BASE}-c0:latest"])

    def test_other_ref_tries_its_own_tags_first(self) -> None:
        self.assertEqual(self.restore(CACHE_TAG="ref-1")[0], [
            f"{self.BASE}-core:ref-1", f"{self.BASE}-core:latest",
            f"{self.BASE}-c0:ref-1-k0", f"{self.BASE}-c0:ref-1", f"{self.BASE}-c0:k0", f"{self.BASE}-c0:latest"])

    def test_own_checkpoint_wins_over_the_default_branchs_exact_key(self) -> None:
        present = (f"{self.BASE}-core:ref-1", f"{self.BASE}-c0:ref-1", f"{self.BASE}-c0:k0")
        tried, _ = self.restore(present, CACHE_TAG="ref-1")
        self.assertEqual(tried[-1], f"{self.BASE}-c0:ref-1")
        self.assertNotIn(f"{self.BASE}-c0:k0", tried)

    def test_first_archive_found_ends_the_search(self) -> None:
        present = (f"{self.BASE}-core:ref-1", f"{self.BASE}-c0:ref-1-k0")
        tried, output = self.restore(present, CACHE_TAG="ref-1")
        self.assertEqual(tried, list(present))
        self.assertNotIn("::warning::", output)

    def test_exact_core_tag_is_used_as_is(self) -> None:
        tried, _ = self.restore(CORE_TAG="ref-1-core", CACHE_TAG="ref-1", MATRIX_KEYS="[]")
        self.assertEqual(tried, [f"{self.BASE}-core:ref-1-core"])

    def test_each_variant_uses_its_own_tags(self) -> None:
        tried, _ = self.restore(COMPLETE_BASE="true", COMPLETE_NVIDIA="", CACHE_TAG="ref-1", CACHE_TAG_NVIDIA="ref-2")
        self.assertEqual(tried, [
            f"{self.NVIDIA}-core:ref-2", f"{self.NVIDIA}-core:latest", f"{self.NVIDIA}-n0:ref-2-m0",
            f"{self.NVIDIA}-n0:ref-2", f"{self.NVIDIA}-n0:m0", f"{self.NVIDIA}-n0:latest"])


class Names(unittest.TestCase):
    def test_iso_is_named_after_image_and_tag(self) -> None:
        self.assertEqual(pr_test.iso_name(IMAGE, "pr-12"), "dakota-pr-12.iso")
        self.assertEqual(pr_test.iso_name("dakota-nvidia", "pr-12"), "dakota-nvidia-pr-12.iso")

    def test_cleanup_names_only_this_pull_requests_objects(self) -> None:
        self.assertEqual(pr_test.iso_objects(["dakota", "dakota-nvidia"], "pr-7"), [
            "dakota-pr-7.iso", "dakota-pr-7.iso-CHECKSUM",
            "dakota-nvidia-pr-7.iso", "dakota-nvidia-pr-7.iso-CHECKSUM"])


class ImageProblem(unittest.TestCase):
    def test_matching_revision_is_accepted(self) -> None:
        inspect = {"Digest": DIGEST, "Labels": {pr_test.REVISION_LABEL: "abc"}}
        self.assertEqual(pr_test.image_problem(inspect, "abc"), "")

    def test_image_without_the_label_is_refused(self) -> None:
        self.assertIn("unknown commit", pr_test.image_problem({"Digest": DIGEST, "Labels": None}, "abc"))

    def test_other_revision_is_refused(self) -> None:
        inspect = {"Digest": DIGEST, "Labels": {pr_test.REVISION_LABEL: "old"}}
        self.assertIn("built from old", pr_test.image_problem(inspect, "abc"))

    def test_missing_digest_is_refused(self) -> None:
        self.assertIn("digest", pr_test.image_problem({"Digest": "latest"}, "abc"))

    def test_empty_head_sha_checks_digest_only(self) -> None:
        self.assertEqual(pr_test.image_problem({"Digest": DIGEST, "Labels": None}), "")
        self.assertIn("digest", pr_test.image_problem({"Digest": "testing"}))


class Rotation(unittest.TestCase):
    def test_rotates_highest_slot_down_and_prunes_overflow(self) -> None:
        present = {
            "dakota-live-testing.iso", "dakota-live-testing.iso-CHECKSUM",
            "dakota-live-testing-backup-1.iso", "dakota-live-testing-backup-1.iso-CHECKSUM",
            "dakota-live-testing-backup-2.iso", "dakota-live-testing-backup-2.iso-CHECKSUM",
            "dakota-live-testing-backup-3.iso", "dakota-live-testing-backup-4.iso",
            "dakota-live-testing-backup-5.iso-CHECKSUM", "dakota-live-latest.iso", "dakota-pr-12.iso",
        }
        moves, deletes = pr_test.rotation_moves(present, "dakota-live-testing.iso")
        self.assertEqual(moves, [
            ("dakota-live-testing-backup-2.iso", "dakota-live-testing-backup-3.iso"),
            ("dakota-live-testing-backup-2.iso-CHECKSUM", "dakota-live-testing-backup-3.iso-CHECKSUM"),
            ("dakota-live-testing-backup-1.iso", "dakota-live-testing-backup-2.iso"),
            ("dakota-live-testing-backup-1.iso-CHECKSUM", "dakota-live-testing-backup-2.iso-CHECKSUM"),
            ("dakota-live-testing.iso", "dakota-live-testing-backup-1.iso"),
            ("dakota-live-testing.iso-CHECKSUM", "dakota-live-testing-backup-1.iso-CHECKSUM"),
        ])
        self.assertEqual(deletes, ["dakota-live-testing-backup-4.iso", "dakota-live-testing-backup-5.iso-CHECKSUM"])

    def test_empty_bucket_is_noop(self) -> None:
        self.assertEqual(pr_test.rotation_moves(set(), "dakota-live-testing.iso"), ([], []))

    def test_rotates_stable_iso_without_touching_testing_isos(self) -> None:
        present = {
            "bluefin-stable-x86_64.iso", "bluefin-stable-x86_64.iso-CHECKSUM",
            "bluefin-stable-x86_64-backup-1.iso", "bluefin-stable-x86_64-backup-1.iso-CHECKSUM",
            "bluefin-testing-x86_64.iso", "bluefin-testing-x86_64-backup-1.iso",
        }
        moves, deletes = pr_test.rotation_moves(present, "bluefin-stable-x86_64.iso")
        self.assertEqual(moves, [
            ("bluefin-stable-x86_64-backup-1.iso", "bluefin-stable-x86_64-backup-2.iso"),
            ("bluefin-stable-x86_64-backup-1.iso-CHECKSUM", "bluefin-stable-x86_64-backup-2.iso-CHECKSUM"),
            ("bluefin-stable-x86_64.iso", "bluefin-stable-x86_64-backup-1.iso"),
            ("bluefin-stable-x86_64.iso-CHECKSUM", "bluefin-stable-x86_64-backup-1.iso-CHECKSUM"),
        ])
        self.assertEqual(deletes, [])


class MetadataProblem(unittest.TestCase):
    good = {"manifest_digest": DIGEST, "image_reference": f"{IMAGE}:pr-1", "esp_mb": 256}

    def test_matching_metadata_is_accepted(self) -> None:
        self.assertEqual(pr_test.metadata_problem(self.good, DIGEST, f"{IMAGE}:pr-1"), "")

    def test_each_mismatch_is_named(self) -> None:
        self.assertIn("carries", pr_test.metadata_problem({**self.good, "manifest_digest": "sha256:b"}, DIGEST, f"{IMAGE}:pr-1"))
        self.assertIn("updates from", pr_test.metadata_problem(self.good, DIGEST, f"{IMAGE}:testing"))
        self.assertIn("ESP", pr_test.metadata_problem({**self.good, "esp_mb": 264}, DIGEST, f"{IMAGE}:pr-1"))
        self.assertIn("ESP", pr_test.metadata_problem({**self.good, "esp_mb": None}, DIGEST, f"{IMAGE}:pr-1"))


class Upload(unittest.TestCase):
    def test_checksum_line_is_what_sha256sum_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dakota-pr-1.iso"
            path.write_bytes(b"iso")
            self.assertEqual(pr_test.checksum_line(path), f"{hashlib.sha256(b'iso').hexdigest()}  dakota-pr-1.iso\n")

    def test_rclone_needs_all_three_credentials(self) -> None:
        full = {"R2_ACCESS_KEY": "k", "R2_SECRET_KEY": "s", "R2_ENDPOINT": "https://e"}
        self.assertEqual(pr_test.rclone_environment(full)["RCLONE_CONFIG_R2_ACCESS_KEY_ID"], "k")
        self.assertEqual(pr_test.rclone_environment(full)["RCLONE_CONFIG_R2_NO_HEAD"], "true")
        for missing in full:
            self.assertIsNone(pr_test.rclone_environment({**full, missing: ""}))

    def test_upload_without_credentials_fails_the_step(self) -> None:
        with mock.patch.dict(os.environ, {"R2_ACCESS_KEY": ""}), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(pr_test.main(["upload-iso", "--iso", "/nonexistent.iso"]), 1)
        self.assertIn("::error::R2 credentials are not configured", out.getvalue())

    def test_upload_rotate_signs_bundle_and_legacy_pair(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iso = Path(tmp) / "dakota-live-testing.iso"
            iso.write_bytes(b"iso")
            checksum = iso.with_name("dakota-live-testing.iso-CHECKSUM")
            calls: list[list[str]] = []

            def fake_run(cmd: list[str], **kwargs):
                calls.append(cmd)
                if cmd[:2] == ["rclone", "lsf"]:
                    return mock.Mock(stdout="")
                return mock.Mock(stdout="")

            env = {"R2_ACCESS_KEY": "k", "R2_SECRET_KEY": "s", "R2_ENDPOINT": "https://e"}
            with mock.patch.dict(os.environ, env), \
                    mock.patch.object(pr_test, "run", side_effect=fake_run), \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(pr_test.main(["upload-iso", "--iso", str(iso), "--rotate"]), 0)

        self.assertEqual(calls[0], [
            "cosign", "sign-blob", "--yes", "--bundle", f"{checksum}.sigstore.json", str(checksum),
        ])
        self.assertEqual(calls[1], [
            "cosign", "sign-blob", "--yes", "--new-bundle-format=false", "--use-signing-config=false",
            "--output-signature", f"{checksum}.sig", "--output-certificate", f"{checksum}.pem", str(checksum),
        ])
        uploaded = [cmd[-1] for cmd in calls if cmd[:2] == ["rclone", "copyto"]]
        self.assertEqual(uploaded, [
            f"{pr_test.R2_BUCKET}/dakota-live-testing.iso-CHECKSUM",
            f"{pr_test.R2_BUCKET}/dakota-live-testing.iso-CHECKSUM.sigstore.json",
            f"{pr_test.R2_BUCKET}/dakota-live-testing.iso-CHECKSUM.sig",
            f"{pr_test.R2_BUCKET}/dakota-live-testing.iso-CHECKSUM.pem",
            f"{pr_test.R2_BUCKET}/dakota-live-testing.iso",
        ])

    def test_torrent_command_uses_projectbluefin_dev_webseed_and_trackers(self) -> None:
        command = pr_test.torrent_command("bluefin-testing-x86_64.iso", "2026-12-10")
        self.assertEqual(command[0], "mktorrent")
        for tracker in pr_test.TORRENT_TRACKERS:
            self.assertIn(tracker, command)
        self.assertEqual(len(pr_test.TORRENT_TRACKERS), 11)
        self.assertIn("https://projectbluefin.dev/bluefin-testing-x86_64.iso", command)
        self.assertNotIn("https://download.projectbluefin.io/bluefin-testing-x86_64.iso", command)
        piece_flag = command.index("-l")
        self.assertEqual(command[piece_flag:piece_flag + 2], ["-l", "22"])
        self.assertEqual(command[-3:], ["-o", "bluefin-testing-x86_64.iso.torrent", "bluefin-testing-x86_64.iso"])

    def test_upload_rotate_with_torrent_uploads_torrent_after_iso(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iso = Path(tmp) / "bluefin-testing-x86_64.iso"
            iso.write_bytes(b"iso")
            torrent = iso.with_name("bluefin-testing-x86_64.iso.torrent")
            torrent_checksum = iso.with_name("bluefin-testing-x86_64.iso.torrent-CHECKSUM")
            calls: list[tuple[list[str], dict]] = []

            def fake_run(cmd: list[str], **kwargs):
                calls.append((cmd, kwargs))
                if cmd[0] == "mktorrent":
                    torrent.write_bytes(b"torrent")
                return mock.Mock(stdout="")

            env = {"R2_ACCESS_KEY": "k", "R2_SECRET_KEY": "s", "R2_ENDPOINT": "https://e"}
            with mock.patch.dict(os.environ, env), \
                    mock.patch.object(pr_test, "run", side_effect=fake_run), \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(pr_test.main(["upload-iso", "--iso", str(iso), "--rotate", "--torrent"]), 0)

            self.assertTrue(torrent_checksum.exists())
            self.assertEqual(
                torrent_checksum.read_text(encoding="utf-8"),
                f"{hashlib.sha256(b'torrent').hexdigest()}  bluefin-testing-x86_64.iso.torrent\n",
            )

        mktorrent_calls = [(cmd, kw) for cmd, kw in calls if cmd[0] == "mktorrent"]
        self.assertEqual(len(mktorrent_calls), 1)
        self.assertEqual(mktorrent_calls[0][1].get("cwd"), iso.parent)
        uploaded = [cmd[-1] for cmd, _ in calls if cmd[:2] == ["rclone", "copyto"]]
        self.assertEqual(uploaded, [
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso-CHECKSUM",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso-CHECKSUM.sigstore.json",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso-CHECKSUM.sig",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso-CHECKSUM.pem",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso.torrent-CHECKSUM",
            f"{pr_test.R2_BUCKET}/bluefin-testing-x86_64.iso.torrent",
        ])


class IsoComment(unittest.TestCase):
    """The pull request comment offers the ISOs a run built, and says
    nothing about ISOs when it built none."""
    NOTES = [pr_test.iso_note("dakota-nvidia-pr-7.iso", 6 << 30, "b" * 64),
             pr_test.iso_note("dakota-pr-7.iso", 5 << 30, "a" * 64)]

    def test_a_note_names_the_download(self) -> None:
        self.assertEqual(self.NOTES[1], {"name": "dakota-pr-7.iso", "url": "https://projectbluefin.dev/dakota-pr-7.iso",
                                         "size": "5.00 GiB", "sha256": "a" * 64})

    def test_no_iso_no_section(self) -> None:
        self.assertEqual(pr_test.iso_section([]), "")
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(pr_test.main(["iso-section", "--notes", str(Path(tmp) / "missing")]), 0)
        self.assertEqual(out.getvalue(), "")

    def test_each_iso_is_a_row_with_link_size_and_checksum(self) -> None:
        section = pr_test.iso_section(self.NOTES)
        self.assertTrue(section.startswith("### Live ISO ready\n"))
        self.assertIn(f"| [dakota-pr-7.iso](https://projectbluefin.dev/dakota-pr-7.iso) | 5.00 GiB | `{'a' * 64}` |", section)
        self.assertLess(section.index("dakota-nvidia-pr-7.iso"), section.index("[dakota-pr-7.iso]"))
        self.assertIn("sha256sum -c dakota-nvidia-pr-7.iso-CHECKSUM", section)
        self.assertIn("deleted automatically when this PR closes", section)

    def test_the_notes_are_read_from_the_folder_the_job_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for note in self.NOTES:
                (Path(tmp) / f"{note['name']}.json").write_text(json.dumps(note))
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pr_test.main(["iso-section", "--notes", tmp]), 0)
        self.assertEqual(out.getvalue(), pr_test.iso_section(self.NOTES))


class LiveIso(unittest.TestCase):
    def test_origin_has_to_be_a_tagged_reference(self) -> None:
        self.assertEqual(live_iso.origin_problem("ghcr.io/projectbluefin/dakota:pr-12"), "")
        for bad in ("", "dakota", "ghcr.io/projectbluefin/dakota", "docker://ghcr.io/a/b:c", "ghcr.io/a/b@sha256:1"):
            self.assertTrue(live_iso.origin_problem(bad), bad)

    def test_sandbox_only_writes_to_mounts(self) -> None:
        command = live_iso.sandbox_command("ghcr.io/projectbluefin/dakota:pr-12")
        mounts = [command[i + 1:i + 3] for i, word in enumerate(command) if word == "--mount"]
        self.assertEqual(mounts, [["/src/.build-iso/image", "/image"], ["/src/.build-iso/work", "/build"],
                                  ["/src/.build-iso/out", "/out"]])
        self.assertEqual(command[-3:], ["/image", "/out", "ghcr.io/projectbluefin/dakota:pr-12"])
        self.assertIn("SOURCE_DATE_EPOCH=1321009871", command)

    def test_bad_origin_stops_before_anything_is_removed(self) -> None:
        with mock.patch.object(live_iso.shutil, "rmtree") as rmtree, mock.patch.object(live_iso.subprocess, "run") as run:
            self.assertEqual(live_iso.main(["docker://x", "not-a-reference"]), 1)
        rmtree.assert_not_called()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
