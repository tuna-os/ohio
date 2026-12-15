#!/usr/bin/env python3
"""Offline regression tests for ohio-pam-keyring-migrate and GDM keyring PAM wiring."""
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
SCRIPT = ROOT / "files/tuna/pam-keyring-migrate/ohio-pam-keyring-migrate"
SERVICE = ROOT / "files/tuna/pam-keyring-migrate/ohio-pam-keyring-migrate.service"
ELEMENT = ROOT / "elements/tuna/pam-keyring-migrate.bst"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("ohio_pam_keyring_migrate", str(SCRIPT))
    spec = importlib.util.spec_from_loader("ohio_pam_keyring_migrate", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ohio_pam_keyring_migrate"] = mod
    loader.exec_module(mod)
    return mod


KEYRING_MIGRATE = _load_module()

GDM_COMMON_STACK = (
    "auth        required      pam_env.so\n"
    "auth        sufficient    pam_unix.so try_first_pass nullresetok\n"
    "account     required      pam_unix.so\n"
    "session     required      pam_unix.so\n"
)

GDM_PW_BOTH_PROVIDERS = (
    "#%PAM-1.0\n"
    "# Local admin comment preserved\n"
    "auth        substack      password-auth\n"
    "auth        optional      pam_gnome_keyring.so\n"
    "-auth       optional      pam_oo7.so\n"
    "account     include       password-auth\n"
    "password    substack      password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
    "session     optional      pam_gnome_keyring.so auto_start\n"
    "-session    optional      pam_oo7.so\n"
)

GDM_PW_OO7_ONLY = (
    "#%PAM-1.0\n"
    "# Local admin comment preserved\n"
    "auth        substack      password-auth\n"
    "-auth       optional      pam_oo7.so\n"
    "account     include       password-auth\n"
    "password    substack      password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
    "-session    optional      pam_oo7.so\n"
)

GDM_AUTOLOGIN_BOTH_PROVIDERS = (
    "#%PAM-1.0\n"
    "auth        required      pam_env.so\n"
    "auth        required      pam_permit.so\n"
    "-auth       optional      pam_gnome_keyring.so\n"
    "-auth       optional      pam_oo7.so\n"
    "account     include       password-auth\n"
    "password    include       password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
    "session     optional      pam_gnome_keyring.so auto_start\n"
    "-session    optional      pam_oo7.so\n"
)

GDM_AUTOLOGIN_OO7_ONLY = (
    "#%PAM-1.0\n"
    "auth        required      pam_env.so\n"
    "auth        required      pam_permit.so\n"
    "-auth       optional      pam_oo7.so\n"
    "account     include       password-auth\n"
    "password    include       password-auth\n"
    "session     substack      password-auth\n"
    "session     include       postlogin\n"
    "-session    optional      pam_oo7.so\n"
)


class PamKeyringMigrateTests(unittest.TestCase):
    def make_tree(
        self,
        *,
        with_gnome_keyring: bool = False,
        with_oo7: bool = True,
        gdm_pw: str = GDM_PW_BOTH_PROVIDERS,
        gdm_autologin: str = GDM_AUTOLOGIN_BOTH_PROVIDERS,
        extra_files: dict[str, str] | None = None,
    ) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        sec = root / "usr/lib/x86_64-linux-gnu/security"
        sec.mkdir(parents=True)
        for mod in ("pam_env.so", "pam_permit.so", "pam_unix.so", "pam_succeed_if.so", "pam_umask.so"):
            (sec / mod).write_bytes(b"ELF")
        if with_oo7:
            (sec / "pam_oo7.so").write_bytes(b"ELF")
        if with_gnome_keyring:
            (sec / "pam_gnome_keyring.so").write_bytes(b"ELF")

        pamd = root / "etc/pam.d"
        pamd.mkdir(parents=True)
        (pamd / "gdm-password").write_text(gdm_pw, encoding="utf-8")
        (pamd / "gdm-autologin").write_text(gdm_autologin, encoding="utf-8")
        (pamd / "password-auth").write_text(GDM_COMMON_STACK, encoding="utf-8")
        (pamd / "postlogin").write_text("session     optional      pam_umask.so silent\n", encoding="utf-8")
        if extra_files:
            for name, content in extra_files.items():
                (pamd / name).write_text(content, encoding="utf-8")
        return root

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )

    def test_clean_oo7_only_image_is_noop(self) -> None:
        root = self.make_tree(gdm_pw=GDM_PW_OO7_ONLY, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        check = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(check.returncode, 0, check.stderr)
        payload = json.loads(check.stdout)
        self.assertTrue(payload["clean"])
        self.assertTrue(payload["oo7_available"])
        self.assertEqual(payload["findings"], [])

        boot = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot.returncode, 0, boot.stderr)
        self.assertFalse((root / "var/lib/ohio/pam-keyring-backups").exists())
        status = json.loads((root / "run/ohio-pam-keyring-migrate/status.json").read_text())
        self.assertEqual(status["status"], "clean")

    def test_switched_gdm_files_detection_migration_idempotence_and_rollback_hold(self) -> None:
        root = self.make_tree()
        orig_mode = (root / "etc/pam.d/gdm-password").stat().st_mode & 0o777

        check = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(check.returncode, 1)
        payload = json.loads(check.stdout)
        self.assertFalse(payload["clean"])
        self.assertEqual(len(payload["findings"]), 4)
        for finding in payload["findings"]:
            self.assertEqual(finding["severity"], "migratable")
            self.assertTrue(finding["oo7_present_in_facility"])
            self.assertTrue(finding["oo7_available_in_image"])
            self.assertTrue(finding["gdm_reachable"])

        diff = self.run_cli("diff", "--root", str(root))
        self.assertEqual(diff.returncode, 0)
        self.assertIn("-auth        optional      pam_gnome_keyring.so", diff.stdout)
        self.assertIn("-session     optional      pam_gnome_keyring.so auto_start", diff.stdout)
        # diff must not write to disk
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)

        boot = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot.returncode, 0, boot.stderr)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_OO7_ONLY)
        self.assertEqual((root / "etc/pam.d/gdm-autologin").read_text(), GDM_AUTOLOGIN_OO7_ONLY)
        self.assertEqual((root / "etc/pam.d/gdm-password").stat().st_mode & 0o777, orig_mode)

        # Post-migration check is clean and second boot is idempotent (still 1 backup).
        self.assertEqual(self.run_cli("check", "--root", str(root)).returncode, 0)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        backups = [
            p for p in (root / "var/lib/ohio/pam-keyring-backups").iterdir()
            if p.is_dir() and not p.is_symlink()
        ]
        self.assertEqual(len(backups), 1)

        # Rollback restores exact original bytes and places a hold respected by subsequent boot.
        rb = self.run_cli("rollback", "--root", str(root))
        self.assertEqual(rb.returncode, 0, rb.stderr)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)
        self.assertEqual((root / "etc/pam.d/gdm-autologin").read_text(), GDM_AUTOLOGIN_BOTH_PROVIDERS)

        boot_after_rb = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot_after_rb.returncode, 0, boot_after_rb.stderr)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)
        status = json.loads((root / "run/ohio-pam-keyring-migrate/status.json").read_text())
        self.assertEqual(status["status"], "held_after_rollback")

        # Explicit apply clears the rollback hold and re-applies cleanly.
        apply_res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(apply_res.returncode, 0, apply_res.stderr)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_OO7_ONLY)

    def test_missing_oo7_in_same_facility_requires_manual_review(self) -> None:
        legacy_no_oo7 = (
            "#%PAM-1.0\n"
            "auth        substack      password-auth\n"
            "auth        optional      pam_gnome_keyring.so\n"
            "session     substack      password-auth\n"
            "session     optional      pam_gnome_keyring.so auto_start\n"
            "-session    optional      pam_oo7.so\n"
        )
        root = self.make_tree(gdm_pw=legacy_no_oo7, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        check = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(check.returncode, 1)
        payload = json.loads(check.stdout)
        by_fac = {f["facility"]: f for f in payload["findings"]}
        # auth lacks pam_oo7.so -> manual_review; session has pam_oo7.so -> migratable.
        self.assertEqual(by_fac["auth"]["severity"], "manual_review")
        self.assertFalse(by_fac["auth"]["oo7_present_in_facility"])
        self.assertEqual(by_fac["session"]["severity"], "migratable")

        boot = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot.returncode, 0, boot.stderr)
        migrated = (root / "etc/pam.d/gdm-password").read_text()
        self.assertIn("auth        optional      pam_gnome_keyring.so\n", migrated)
        self.assertNotIn("pam_gnome_keyring.so auto_start", migrated)
        self.assertIn("-session    optional      pam_oo7.so\n", migrated)

    def test_missing_oo7_module_or_enforcing_control_is_not_auto_modified(self) -> None:
        root_no_oo7 = self.make_tree(with_oo7=False)
        res_no_oo7 = self.run_cli("apply", "--root", str(root_no_oo7))
        self.assertEqual(res_no_oo7.returncode, 1)
        self.assertEqual((root_no_oo7 / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)

        enforcing_gdm = (
            "#%PAM-1.0\n"
            "auth        required      pam_gnome_keyring.so\n"
            "-auth       optional      pam_oo7.so\n"
            "session     [success=ok default=die] pam_gnome_keyring.so auto_start\n"
            "-session    optional      pam_oo7.so\n"
        )
        root_enf = self.make_tree(gdm_pw=enforcing_gdm, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        res_enf = self.run_cli("apply", "--root", str(root_enf))
        self.assertEqual(res_enf.returncode, 1)
        self.assertEqual((root_enf / "etc/pam.d/gdm-password").read_text(), enforcing_gdm)

    def test_when_pam_gnome_keyring_exists_nothing_is_migrated(self) -> None:
        root = self.make_tree(with_gnome_keyring=True)
        self.assertEqual(self.run_cli("check", "--root", str(root)).returncode, 0)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)

    def test_empty_security_dir_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "etc/pam.d").mkdir(parents=True)
            (root / "etc/pam.d/gdm-password").write_text(GDM_PW_BOTH_PROVIDERS, encoding="utf-8")
            (root / "usr/lib64/security").mkdir(parents=True)

            self.assertEqual(self.run_cli("check", "--root", str(root)).returncode, 2)
            self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
            self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_BOTH_PROVIDERS)

    def test_per_facility_jump_adjustment_and_skip_guard_collapse(self) -> None:
        custom_gdm = (
            "#%PAM-1.0\n"
            "auth        [success=2 default=ignore] pam_succeed_if.so user != root quiet\n"
            "auth        optional      pam_unix.so\n"
            "auth        optional      pam_gnome_keyring.so\n"
            "-auth       optional      pam_oo7.so\n"
            "session     [success=1 default=ignore] pam_succeed_if.so service !~ gdm* quiet\n"
            "session     optional      pam_gnome_keyring.so auto_start\n"
            "-session    optional      pam_oo7.so\n"
        )
        root = self.make_tree(gdm_pw=custom_gdm, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        expected = (
            "#%PAM-1.0\n"
            "auth        [success=1 default=ignore] pam_succeed_if.so user != root quiet\n"
            "auth        optional      pam_unix.so\n"
            "-auth       optional      pam_oo7.so\n"
            "-session    optional      pam_oo7.so\n"
        )
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), expected)

    def test_jump_crossing_substack_falls_back_to_manual_review(self) -> None:
        unsafe_gdm = (
            "#%PAM-1.0\n"
            "auth        [success=2 default=ignore] pam_succeed_if.so user != root quiet\n"
            "auth        substack      password-auth\n"
            "auth        optional      pam_gnome_keyring.so\n"
            "-auth       optional      pam_oo7.so\n"
        )
        root = self.make_tree(gdm_pw=unsafe_gdm, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 1)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), unsafe_gdm)

    def test_absolute_isa_path_and_line_continuations(self) -> None:
        continued = (
            "#%PAM-1.0\n"
            "auth        optional \\\n"
            "  /usr/lib/$ISA/security/pam_gnome_keyring.so\n"
            "-auth       optional      pam_oo7.so\n"
            "session     optional \\\n"
            "  /usr/lib/x86_64-linux-gnu/security/pam_gnome_keyring.so \\\n"
            "  auto_start\n"
            "-session    optional      pam_oo7.so\n"
        )
        root = self.make_tree(gdm_pw=continued, gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        expected = (
            "#%PAM-1.0\n"
            "-auth       optional      pam_oo7.so\n"
            "-session    optional      pam_oo7.so\n"
        )
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), expected)

    def test_symlink_is_skipped_and_checksum_mismatch_aborts_rollback(self) -> None:
        root = self.make_tree(gdm_autologin=GDM_AUTOLOGIN_OO7_ONLY)
        res = self.run_cli("apply", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)

        latest = root / "var/lib/ohio/pam-keyring-backups/latest"
        (latest / "gdm-password").write_text("tampered\n", encoding="utf-8")
        rb = self.run_cli("rollback", "--root", str(root))
        self.assertNotEqual(rb.returncode, 0)
        self.assertEqual((root / "etc/pam.d/gdm-password").read_text(), GDM_PW_OO7_ONLY)

        outside = root / "outside-secret"
        outside.write_text("keep-me\n", encoding="utf-8")
        (root / "etc/pam.d/gdm-password").unlink()
        (root / "etc/pam.d/gdm-password").symlink_to(outside)
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual(outside.read_text(), "keep-me\n")

    def test_repo_wiring_element_unit_just_and_system_proof(self) -> None:
        element = ELEMENT.read_text()
        self.assertIn("core/sandbox-tools.bst", element)
        self.assertIn("freedesktop-sdk.bst:components/python3.bst", element)
        self.assertIn("%{prefix}/libexec/ohio-pam-keyring-migrate", element)
        self.assertIn("ohio-pam-keyring-migrate.service", element)
        self.assertIn("multi-user.target.wants/ohio-pam-keyring-migrate.service", element)
        self.assertIn("enable ohio-pam-keyring-migrate.service", element)

        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("tuna/pam-keyring-migrate.bst", deps)

        service = SERVICE.read_text()
        for unit in (
            "systemd-user-sessions.service",
            "accounts-daemon.service",
            "display-manager.service",
            "gdm.service",
            "ohio-pam-migrate.service",
        ):
            self.assertIn(f"Before={unit}", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-pam-keyring-migrate boot", service)

        system_just = (ROOT / "files/just-overrides/system.just").read_text()
        self.assertIn("check-pam-keyring:", system_just)
        self.assertIn('migrate-pam-keyring action="apply":', system_just)
        self.assertIn("{{ quote(action) }}", system_just)

        proof = (ROOT / "scripts/system-proof.sh").read_text()
        self.assertIn("pam_gnome_keyring.so", proof)
        self.assertIn("gdm-autologin", proof)
        self.assertIn("ohio-pam-keyring-migrate", proof)

        if shutil.which("just"):
            parsed = subprocess.run(
                ["just", "--justfile", str(ROOT / "files/just-overrides/system.just"), "--list"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertIn("check-pam-keyring", parsed.stdout)
            self.assertIn("migrate-pam-keyring", parsed.stdout)


if __name__ == "__main__":
    unittest.main()
