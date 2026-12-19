#!/usr/bin/env python3
"""Offline regression tests for ohio-pam-migrate and PAM switch wiring."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/pam-migrate/ohio-pam-migrate"
SERVICE = ROOT / "files/tuna/pam-migrate/ohio-pam-migrate.service"
ELEMENT = ROOT / "elements/tuna/pam-migrate.bst"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("ohio_pam_migrate", str(SCRIPT))
    spec = importlib.util.spec_from_loader("ohio_pam_migrate", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ohio_pam_migrate"] = mod
    loader.exec_module(mod)
    return mod


PAM_MIGRATE = _load_module()

CLASSIC_POSTLOGIN = (
    "session     optional      pam_umask.so silent\n"
    "session     [success=1 default=ignore] pam_succeed_if.so service !~ gdm* service !~ su* quiet\n"
    "session     [default=1]   pam_lastlog.so nowtmp showfailed\n"
    "session     optional      pam_lastlog.so silent noupdate showfailed\n"
)

SEALED_POSTLOGIN = "session     optional      pam_umask.so silent\n"

GDM_PW_STACK = (
    "#%PAM-1.0\n"
    "auth        substack      password-auth\n"
    "account     include       password-auth\n"
    "password    substack      password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
)

GDM_AUTOLOGIN = (
    "#%PAM-1.0\n"
    "auth        required      pam_env.so\n"
    "auth        required      pam_permit.so\n"
    "account     include       password-auth\n"
    "password    include       password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
)

COMMON_AUTH_STACK = (
    "auth        required      pam_env.so\n"
    "auth        sufficient    pam_unix.so try_first_pass nullresetok\n"
    "account     required      pam_unix.so\n"
    "password    required      pam_unix.so\n"
    "session     required      pam_unix.so\n"
)


class PamMigrateTests(unittest.TestCase):
    def make_tree(self, *, with_lastlog: bool = False, postlogin: str = CLASSIC_POSTLOGIN) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        sec = root / "usr/lib/x86_64-linux-gnu/security"
        sec.mkdir(parents=True)
        for mod in ("pam_umask.so", "pam_succeed_if.so", "pam_env.so", "pam_permit.so", "pam_unix.so", "pam_exec.so"):
            (sec / mod).write_bytes(b"ELF")
        if with_lastlog:
            (sec / "pam_lastlog.so").write_bytes(b"ELF")

        pamd = root / "etc/pam.d"
        pamd.mkdir(parents=True)
        (pamd / "gdm-password").write_text(GDM_PW_STACK, encoding="utf-8")
        (pamd / "gdm-autologin").write_text(GDM_AUTOLOGIN, encoding="utf-8")
        (pamd / "password-auth").write_text(COMMON_AUTH_STACK, encoding="utf-8")
        (pamd / "postlogin").write_text(postlogin, encoding="utf-8")
        (pamd / "postlogin").chmod(0o644)
        return root

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )

    def test_clean_image_is_noop(self) -> None:
        root = self.make_tree(postlogin=SEALED_POSTLOGIN)
        res = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["clean"])
        self.assertEqual(payload["findings"], [])

        boot = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot.returncode, 0, boot.stderr)
        self.assertFalse((root / "var/lib/ohio/pam-backups").exists())
        status = json.loads((root / "run/ohio-pam-migrate/status.json").read_text())
        self.assertEqual(status["status"], "clean")

    def test_spdx_license_sidecars_are_not_pam_files(self) -> None:
        # REUSE ships SPDX sidecars such as /etc/pam.d/chfn.license next to
        # the PAM files; PAM never reads them, so check must not flag them.
        root = self.make_tree(postlogin=SEALED_POSTLOGIN)
        (root / "etc/pam.d/chfn.license").write_text(
            "SPDX-FileCopyrightText: 1990 - 1994 Julianne Frances Haugh\n"
            "SPDX-License-Identifier: BSD-3-Clause\n",
            encoding="utf-8",
        )
        res = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(json.loads(res.stdout)["clean"])

    def test_classic_postlogin_detection_migration_and_rollback(self) -> None:
        root = self.make_tree(postlogin=CLASSIC_POSTLOGIN)
        check = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(check.returncode, 1)
        payload = json.loads(check.stdout)
        self.assertFalse(payload["clean"])
        self.assertEqual(len(payload["findings"]), 2)
        for finding in payload["findings"]:
            self.assertEqual(finding["severity"], "migratable")
            self.assertTrue(finding["gdm_reachable"])
            self.assertIn("gdm-password -> postlogin", finding["gdm_paths"])
            self.assertIn("gdm-autologin -> postlogin", finding["gdm_paths"])

        diff = self.run_cli("diff", "--root", str(root))
        self.assertEqual(diff.returncode, 0)
        self.assertIn("-session     [default=1]   pam_lastlog.so", diff.stdout)
        self.assertIn("-session     [success=1 default=ignore] pam_succeed_if.so", diff.stdout)
        # diff must not modify disk
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)

        boot = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot.returncode, 0, boot.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), SEALED_POSTLOGIN)
        self.assertEqual((root / "etc/pam.d/postlogin").stat().st_mode & 0o777, 0o644)

        # Post-migration check is clean and second boot is idempotent (only 1 backup created).
        self.assertEqual(self.run_cli("check", "--root", str(root)).returncode, 0)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        backups = [p for p in (root / "var/lib/ohio/pam-backups").iterdir() if not p.is_symlink()]
        self.assertEqual(len(backups), 1)

        # Rollback restores exact original bytes and permissions.
        rb = self.run_cli("rollback", "--root", str(root))
        self.assertEqual(rb.returncode, 0, rb.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)

    def test_boot_after_rollback_holds_and_apply_clears_hold(self) -> None:
        root = self.make_tree(postlogin=CLASSIC_POSTLOGIN)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), SEALED_POSTLOGIN)

        rb = self.run_cli("rollback", "--root", str(root))
        self.assertEqual(rb.returncode, 0, rb.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)

        # The next boot must not undo the explicit rollback.
        boot_after_rb = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot_after_rb.returncode, 0, boot_after_rb.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)
        status = json.loads((root / "run/ohio-pam-migrate/status.json").read_text())
        self.assertEqual(status["status"], "held_after_rollback")
        self.assertTrue((root / "var/lib/ohio/pam-backups/rollback-hold.json").is_file())

        # Explicit apply clears the hold and re-applies the migration.
        apply_res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(apply_res.returncode, 0, apply_res.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), SEALED_POSTLOGIN)
        self.assertFalse((root / "var/lib/ohio/pam-backups/rollback-hold.json").exists())

        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), SEALED_POSTLOGIN)

    def test_preserves_local_policy_comments_and_trailing_session_rules(self) -> None:
        custom = (
            "#%PAM-1.0\n"
            "# Local corporate umask and audit hook\n"
            "session     optional      pam_umask.so umask=0077 silent\n"
            "session     [success=1 default=ignore] pam_succeed_if.so service !~ gdm* service !~ su* quiet\n"
            "session     [default=1]   pam_lastlog.so nowtmp showfailed\n"
            "session     optional      pam_lastlog.so silent noupdate showfailed\n"
            "session     optional      pam_exec.so /usr/local/bin/local-audit\n"
        )
        expected = (
            "#%PAM-1.0\n"
            "# Local corporate umask and audit hook\n"
            "session     optional      pam_umask.so umask=0077 silent\n"
            "session     optional      pam_exec.so /usr/local/bin/local-audit\n"
        )
        root = self.make_tree(postlogin=custom)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), expected)
        self.assertEqual(self.run_cli("check", "--root", str(root)).returncode, 0)

    def test_adjusts_surviving_jump_when_non_removed_rule_is_in_window(self) -> None:
        mixed = (
            "session     [success=2 default=ignore] pam_succeed_if.so service !~ gdm* quiet\n"
            "session     optional      pam_umask.so silent\n"
            "session     [default=1]   pam_lastlog.so nowtmp\n"
            "session     optional      pam_exec.so /usr/local/bin/local-audit\n"
        )
        expected = (
            "session     [success=1 default=ignore] pam_succeed_if.so service !~ gdm* quiet\n"
            "session     optional      pam_umask.so silent\n"
            "session     optional      pam_exec.so /usr/local/bin/local-audit\n"
        )
        root = self.make_tree(postlogin=mixed)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), expected)

    def test_enforcing_or_unknown_missing_modules_are_never_auto_removed(self) -> None:
        enforcing = (
            "session     optional      pam_umask.so silent\n"
            "session     required      pam_lastlog.so\n"
            "session     optional      pam_custom_missing.so\n"
        )
        root = self.make_tree(postlogin=enforcing)
        (root / "etc/pam.d/system-auth").write_text("auth required pam_unknown.so\n", encoding="utf-8")

        apply_res = self.run_cli("apply", "--root", str(root), "--json")
        self.assertEqual(apply_res.returncode, 1)
        data = json.loads(apply_res.stdout)
        self.assertEqual(data["applied"], [])
        self.assertEqual(len(data["manual_review"]), 3)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), enforcing)
        self.assertEqual((root / "etc/pam.d/system-auth").read_text(), "auth required pam_unknown.so\n")

    def test_leading_dash_optional_if_missing_is_not_flagged(self) -> None:
        text = "session     optional      pam_umask.so silent\n-session    optional      pam_absent.so\n"
        root = self.make_tree(postlogin=text)
        res = self.run_cli("check", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_when_pam_lastlog_exists_nothing_is_migrated(self) -> None:
        root = self.make_tree(with_lastlog=True, postlogin=CLASSIC_POSTLOGIN)
        res = self.run_cli("check", "--root", str(root))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)

    def test_empty_security_dir_refuses_to_declare_modules_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "etc/pam.d").mkdir(parents=True)
            (root / "etc/pam.d/postlogin").write_text(CLASSIC_POSTLOGIN, encoding="utf-8")
            (root / "usr/lib64/security").mkdir(parents=True)

            check = self.run_cli("check", "--root", str(root))
            self.assertEqual(check.returncode, 2)
            # boot must not block startup or touch files on a partial root
            boot = self.run_cli("boot", "--root", str(root))
            self.assertEqual(boot.returncode, 0)
            self.assertEqual((root / "etc/pam.d/postlogin").read_text(), CLASSIC_POSTLOGIN)

    def test_absolute_module_path_and_line_continuations(self) -> None:
        text = (
            "session optional pam_umask.so silent\n"
            "session optional \\\n"
            "  /usr/lib/x86_64-linux-gnu/security/pam_lastlog.so \\\n"
            "  silent\n"
        )
        root = self.make_tree(postlogin=text)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), "session optional pam_umask.so silent\n")

    def test_symlink_is_never_overwritten_and_checksum_mismatch_aborts_rollback(self) -> None:
        root = self.make_tree(postlogin=CLASSIC_POSTLOGIN)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)

        # Corrupt backup payload and verify rollback refuses to write corrupted data.
        latest = root / "var/lib/ohio/pam-backups/latest"
        (latest / "postlogin").write_text("tampered\n", encoding="utf-8")
        rb = self.run_cli("rollback", "--root", str(root))
        self.assertNotEqual(rb.returncode, 0)
        self.assertEqual((root / "etc/pam.d/postlogin").read_text(), SEALED_POSTLOGIN)

        # Symlink target in /etc/pam.d is skipped rather than overwritten.
        outside = root / "outside-secret"
        outside.write_text("keep-me\n", encoding="utf-8")
        (root / "etc/pam.d/postlogin").unlink()
        (root / "etc/pam.d/postlogin").symlink_to(outside)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual(outside.read_text(), "keep-me\n")

    def test_repo_wiring_element_unit_just_and_system_proof(self) -> None:
        element = ELEMENT.read_text()
        self.assertIn("core/sandbox-tools.bst", element)
        self.assertIn("freedesktop-sdk.bst:components/python3.bst", element)
        self.assertIn("/usr/libexec/ohio-pam-migrate", element)
        self.assertIn("ohio-pam-migrate.service", element)
        self.assertIn("enable ohio-pam-migrate.service", element)

        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("tuna/pam-migrate.bst", deps)

        service = SERVICE.read_text()
        for unit in ("systemd-user-sessions.service", "display-manager.service", "gdm.service"):
            self.assertIn(f"Before={unit}", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-pam-migrate boot", service)

        system_just = (ROOT / "files/just-overrides/system.just").read_text()
        self.assertIn("check-pam:", system_just)
        self.assertIn("migrate-pam action=\"apply\":", system_just)
        self.assertIn("{{ quote(action) }}", system_just)

        proof = (ROOT / "scripts/system-proof.sh").read_text()
        self.assertIn("PAM adding faulty module", proof)
        self.assertIn("gdm-autologin", proof)
        self.assertIn("ohio-pam-migrate", proof)

        if shutil.which("just"):
            parsed = subprocess.run(
                ["just", "--justfile", str(ROOT / "files/just-overrides/system.just"), "--list"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertIn("check-pam", parsed.stdout)
            self.assertIn("migrate-pam", parsed.stdout)


if __name__ == "__main__":
    unittest.main()
