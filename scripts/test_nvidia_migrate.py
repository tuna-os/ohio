#!/usr/bin/env python3
"""Offline regression tests for ohio-nvidia-migrate, packaging wiring, and README docs."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/nvidia-migrate/ohio-nvidia-migrate"
SERVICE = ROOT / "files/tuna/nvidia-migrate/ohio-nvidia-migrate.service"
ELEMENT = ROOT / "elements/tuna/nvidia-migrate.bst"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("ohio_nvidia_migrate", str(SCRIPT))
    spec = importlib.util.spec_from_loader("ohio_nvidia_migrate", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ohio_nvidia_migrate"] = mod
    loader.exec_module(mod)
    return mod


NVIDIA_MIGRATE = _load_module()

STOCK_MODULES_LOAD = "nvidia\nnvidia-modeset\nnvidia-drm\nnvidia-uvm\n"
STOCK_MODPROBE_NVIDIA = NVIDIA_MIGRATE.STOCK_MODPROBE_NVIDIA_VARIANTS[-1]
STOCK_BLACKLIST_NOUVEAU = "blacklist nouveau\noptions nouveau modeset=0\n"
STOCK_OPENCL_ICD = "libnvidia-opencl.so.1\n"
STOCK_EGL_JSON = json.dumps(
    {"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0"}},
    indent=4,
) + "\n"


class NvidiaMigrateTests(unittest.TestCase):
    def make_tree(
        self,
        *,
        with_kernel_tree: bool = True,
        with_nvidia_modules: bool = False,
        with_wmi_backlight_only: bool = True,
        with_stock_configs: bool = True,
        with_dangling_links: bool = True,
        with_unit_files: bool = False,
    ) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)

        if with_kernel_tree:
            kdir = root / "usr/lib/modules/7.3.8"
            (kdir / "kernel/drivers/platform/x86").mkdir(parents=True)
            (kdir / "modules.dep").write_text("", encoding="utf-8")
            if with_wmi_backlight_only:
                (kdir / "kernel/drivers/platform/x86/nvidia-wmi-ec-backlight.ko.zst").write_bytes(b"MOD")
            if with_nvidia_modules:
                extra = kdir / "extra/nvidia"
                extra.mkdir(parents=True)
                for mod in ("nvidia.ko.zst", "nvidia-modeset.ko.zst", "nvidia-drm.ko.zst", "nvidia-uvm.ko.zst"):
                    (extra / mod).write_bytes(b"NVMOD")

        if with_stock_configs:
            ml = root / "etc/modules-load.d"
            mp = root / "etc/modprobe.d"
            ocl = root / "etc/OpenCL/vendors"
            egl = root / "etc/glvnd/egl_vendor.d"
            for d in (ml, mp, ocl, egl):
                d.mkdir(parents=True)
            (ml / "nvidia.conf").write_text(STOCK_MODULES_LOAD, encoding="utf-8")
            (mp / "nvidia.conf").write_text(STOCK_MODPROBE_NVIDIA, encoding="utf-8")
            (mp / "blacklist-nouveau.conf").write_text(STOCK_BLACKLIST_NOUVEAU, encoding="utf-8")
            (ocl / "nvidia.icd").write_text(STOCK_OPENCL_ICD, encoding="utf-8")
            (egl / "10_nvidia.json").write_text(STOCK_EGL_JSON, encoding="utf-8")

        if with_unit_files:
            sys_units = root / "usr/lib/systemd/system"
            sys_units.mkdir(parents=True)
            for unit in NVIDIA_MIGRATE.NVIDIA_SYSTEMD_UNITS:
                (sys_units / unit).write_text("[Unit]\n", encoding="utf-8")

        if with_dangling_links:
            etc_sys = root / "etc/systemd/system"
            wants_map = {
                "multi-user.target.wants": (
                    "nvidia-cdi-refresh.path",
                    "nvidia-cdi-refresh.service",
                    "nvidia-device-nodes.service",
                    "nvidia-powerd.service",
                ),
                "systemd-suspend.service.wants": ("nvidia-suspend.service", "nvidia-resume.service"),
                "systemd-hibernate.service.wants": ("nvidia-hibernate.service", "nvidia-resume.service"),
                "systemd-suspend-then-hibernate.service.wants": (
                    "nvidia-suspend-then-hibernate.service",
                    "nvidia-resume.service",
                ),
            }
            for wants_dir, units in wants_map.items():
                d = etc_sys / wants_dir
                d.mkdir(parents=True)
                for unit in units:
                    (d / unit).symlink_to(f"/usr/lib/systemd/system/{unit}")

        return root

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_dakota_nvidia_switch_leftovers_are_cleaned_on_boot(self) -> None:
        root = self.make_tree()

        check_before = self.run_cli("check", "--root", str(root), "--json")
        self.assertEqual(check_before.returncode, 1, check_before.stderr)
        before_data = json.loads(check_before.stdout)
        self.assertFalse(before_data["clean"])
        self.assertFalse(before_data["nvidia_active"])
        self.assertEqual(
            sorted(before_data["migratable_files"]),
            [
                "/etc/OpenCL/vendors/nvidia.icd",
                "/etc/glvnd/egl_vendor.d/10_nvidia.json",
                "/etc/modprobe.d/blacklist-nouveau.conf",
                "/etc/modprobe.d/nvidia.conf",
                "/etc/modules-load.d/nvidia.conf",
            ],
        )
        self.assertEqual(len(before_data["migratable_symlinks"]), 10)

        diff_res = self.run_cli("diff", "--root", str(root))
        self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
        self.assertIn("--- a/etc/modules-load.d/nvidia.conf", diff_res.stdout)
        self.assertIn("- symlink /etc/systemd/system/multi-user.target.wants/nvidia-device-nodes.service", diff_res.stdout)

        boot_res = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot_res.returncode, 0, boot_res.stderr)

        for rel in (
            "etc/modules-load.d/nvidia.conf",
            "etc/modprobe.d/nvidia.conf",
            "etc/modprobe.d/blacklist-nouveau.conf",
            "etc/OpenCL/vendors/nvidia.icd",
            "etc/glvnd/egl_vendor.d/10_nvidia.json",
            "etc/systemd/system/multi-user.target.wants/nvidia-cdi-refresh.path",
            "etc/systemd/system/multi-user.target.wants/nvidia-cdi-refresh.service",
            "etc/systemd/system/multi-user.target.wants/nvidia-device-nodes.service",
            "etc/systemd/system/systemd-suspend.service.wants/nvidia-suspend.service",
            "etc/systemd/system/systemd-suspend.service.wants/nvidia-resume.service",
        ):
            self.assertFalse((root / rel).exists() or (root / rel).is_symlink(), rel)

        status = json.loads((root / "run/ohio-nvidia-migrate/status.json").read_text())
        self.assertEqual(status["status"], "migrated")
        self.assertEqual(len(status["removed_files"]), 5)
        self.assertEqual(len(status["removed_symlinks"]), 10)

        check_after = self.run_cli("check", "--root", str(root))
        self.assertEqual(check_after.returncode, 0, check_after.stdout + check_after.stderr)

    def test_historical_modprobe_nvidia_variants_are_recognized(self) -> None:
        for idx, variant in enumerate(NVIDIA_MIGRATE.STOCK_MODPROBE_NVIDIA_VARIANTS):
            with self.subTest(variant=idx):
                root = self.make_tree(with_stock_configs=False, with_dangling_links=False)
                mp = root / "etc/modprobe.d"
                mp.mkdir(parents=True)
                (mp / "nvidia.conf").write_text(variant, encoding="utf-8")
                res = self.run_cli("boot", "--root", str(root))
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertFalse((mp / "nvidia.conf").exists())

    def test_active_nvidia_image_is_untouched(self) -> None:
        root = self.make_tree(with_nvidia_modules=True, with_unit_files=True)
        res = self.run_cli("boot", "--root", str(root))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((root / "etc/modules-load.d/nvidia.conf").is_file())
        self.assertTrue((root / "etc/modprobe.d/blacklist-nouveau.conf").is_file())
        self.assertTrue((root / "etc/systemd/system/multi-user.target.wants/nvidia-device-nodes.service").is_symlink())
        status = json.loads((root / "run/ohio-nvidia-migrate/status.json").read_text())
        self.assertEqual(status["status"], "active_nvidia")
        self.assertTrue(status["nvidia_active"])

    def test_fail_closed_when_kernel_module_tree_is_absent(self) -> None:
        root = self.make_tree(with_kernel_tree=False)
        check_res = self.run_cli("check", "--root", str(root))
        self.assertEqual(check_res.returncode, 2)
        boot_res = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot_res.returncode, 0)
        self.assertTrue((root / "etc/modules-load.d/nvidia.conf").is_file())

    def test_preserves_local_customizations_and_masks(self) -> None:
        root = self.make_tree(with_stock_configs=False, with_dangling_links=False)
        ml = root / "etc/modules-load.d"
        mp = root / "etc/modprobe.d"
        etc_sys = root / "etc/systemd/system"
        ml.mkdir(parents=True)
        mp.mkdir(parents=True)
        (etc_sys / "multi-user.target.wants").mkdir(parents=True)

        custom_ml = "# Local customization\nnvidia\nvfio-pci\n"
        custom_mp = "# Keep nouveau disabled for custom setup\nblacklist nouveau\n"
        custom_other = "options nouveau modeset=0\n"
        (ml / "nvidia.conf").write_text(custom_ml, encoding="utf-8")
        (mp / "blacklist-nouveau.conf").write_text(custom_mp, encoding="utf-8")
        (mp / "99-local.conf").write_text(custom_other, encoding="utf-8")
        (etc_sys / "multi-user.target.wants/nvidia-device-nodes.service").symlink_to("/dev/null")
        (etc_sys / "nvidia-powerd.service").write_text("[Unit]\nDescription=Local override\n", encoding="utf-8")

        boot_res = self.run_cli("boot", "--root", str(root))
        self.assertEqual(boot_res.returncode, 0, boot_res.stderr)

        self.assertEqual((ml / "nvidia.conf").read_text(), custom_ml)
        self.assertEqual((mp / "blacklist-nouveau.conf").read_text(), custom_mp)
        self.assertEqual((mp / "99-local.conf").read_text(), custom_other)
        self.assertEqual(os.readlink(etc_sys / "multi-user.target.wants/nvidia-device-nodes.service"), "/dev/null")
        self.assertTrue((etc_sys / "nvidia-powerd.service").is_file())

        status = json.loads((root / "run/ohio-nvidia-migrate/status.json").read_text())
        self.assertEqual(status["status"], "manual_review")
        self.assertEqual(len(status["manual_review"]), 4)

    def test_rollback_and_rollback_hold_across_boots(self) -> None:
        root = self.make_tree()
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertFalse((root / "etc/modules-load.d/nvidia.conf").exists())

        rb_res = self.run_cli("rollback", "--root", str(root), "--json")
        self.assertEqual(rb_res.returncode, 0, rb_res.stderr)
        rb_data = json.loads(rb_res.stdout)
        self.assertEqual(len(rb_data["restored_files"]), 5)
        self.assertEqual(len(rb_data["restored_symlinks"]), 10)
        self.assertEqual((root / "etc/modules-load.d/nvidia.conf").read_text(), STOCK_MODULES_LOAD)
        self.assertEqual(
            os.readlink(root / "etc/systemd/system/multi-user.target.wants/nvidia-device-nodes.service"),
            "/usr/lib/systemd/system/nvidia-device-nodes.service",
        )

        # Subsequent boot must respect explicit rollback hold.
        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        status = json.loads((root / "run/ohio-nvidia-migrate/status.json").read_text())
        self.assertEqual(status["status"], "held_after_rollback")
        self.assertTrue((root / "etc/modules-load.d/nvidia.conf").is_file())

        # Explicit apply clears the hold.
        self.assertEqual(self.run_cli("apply", "--root", str(root)).returncode, 0)
        self.assertFalse((root / "etc/modules-load.d/nvidia.conf").exists())
        self.assertFalse((root / "var/lib/ohio/nvidia-backups/rollback-hold.json").exists())

    def test_refuses_symlink_escape_outside_root(self) -> None:
        root = self.make_tree(with_stock_configs=False, with_dangling_links=False)
        outside = root.parent / "outside-secret.conf"
        outside.write_text(STOCK_MODULES_LOAD, encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))

        ml = root / "etc/modules-load.d"
        ml.mkdir(parents=True)
        (ml / "nvidia.conf").symlink_to(outside)

        self.assertEqual(self.run_cli("boot", "--root", str(root)).returncode, 0)
        self.assertEqual(outside.read_text(), STOCK_MODULES_LOAD)
        self.assertTrue((ml / "nvidia.conf").is_symlink())

    def test_repo_wiring_element_unit_just_proof_and_readme(self) -> None:
        element = ELEMENT.read_text()
        self.assertIn("core/sandbox-tools.bst", element)
        self.assertIn("freedesktop-sdk.bst:components/python3.bst", element)
        self.assertIn("%{prefix}/libexec/ohio-nvidia-migrate", element)
        self.assertIn("ohio-nvidia-migrate.service", element)
        self.assertIn("sysinit.target.wants/ohio-nvidia-migrate.service", element)
        self.assertIn("enable ohio-nvidia-migrate.service", element)

        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("tuna/nvidia-migrate.bst", deps)

        service = SERVICE.read_text()
        self.assertIn("DefaultDependencies=no", service)
        self.assertIn("Before=systemd-modules-load.service", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-nvidia-migrate boot", service)

        system_just = (ROOT / "files/just-overrides/system.just").read_text()
        self.assertIn("check-nvidia:", system_just)
        self.assertIn('migrate-nvidia action="apply":', system_just)
        self.assertIn("{{ quote(action) }}", system_just)

        proof = (ROOT / "scripts/system-proof.sh").read_text()
        self.assertIn("ohio-nvidia-migrate", proof)

        readme = (ROOT / "README.md").read_text()
        self.assertIn("ghcr.io/tuna-os/ohio-nvidia:testing", readme)
        self.assertIn("lspci -nnk", readme)
        self.assertIn("bootc rollback", readme)

        if shutil.which("just"):
            parsed = subprocess.run(
                ["just", "--justfile", str(ROOT / "files/just-overrides/system.just"), "--list"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertIn("check-nvidia", parsed.stdout)
            self.assertIn("migrate-nvidia", parsed.stdout)


if __name__ == "__main__":
    unittest.main()
