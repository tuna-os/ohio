"""Invariants of the TunaOS live ISO and install tests (ohio/, iso.justfile).

Each test pins a contract that broke at least once in tuna-os/tromso
(docs/ci-and-iso-pipeline.md there, "Troubleshooting log"), or a fact the
Ohio port depends on. They read files only: no image, VM or network.
"""

from __future__ import annotations

import configparser
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "ohio" / "src"
WORKFLOWS = ROOT / ".github" / "workflows"
LABEL = "OHIO_LIVE"
READY = "OHIO_LIVE_READY"


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class LiveIsoInvariants(unittest.TestCase):
    def test_installer_app_id_has_one_source(self):
        # tromso: install-flatpaks and configure-live named different apps and
        # the installer never launched. Both now read installer-app-id.
        app_id = text(SRC / "installer-app-id").strip()
        self.assertRegex(app_id, r"^[A-Za-z0-9_.-]+$")
        for script in ("install-flatpaks.sh", "configure-live.sh"):
            body = text(SRC / script)
            self.assertIn('installer-app-id")', body, script)
            self.assertNotIn(app_id, body, f"{script} hardcodes {app_id}")
        self.assertNotIn(app_id, text(SRC / "flatpaks"))

    def test_live_hostname_is_written_into_the_squashfs_tree(self):
        # #495: a tmpfiles "f" line never replaced the empty /etc/hostname, so
        # the live system took its name from the network.
        recipe = text(ROOT / "iso.justfile")
        write = recipe.index('> \\"\\${SQUASHFS_ROOT}/etc/hostname')
        self.assertIn("SIBLING_LIVE_HOSTNAME", recipe[write - 120 : write])
        self.assertLess(write, recipe.index('mksquashfs \\"'))
        self.assertNotIn("/etc/hostname", text(SRC / "configure-live.sh"))

    def test_installer_is_built_in_without_a_flatpak_remote(self):
        # The installer comes from the digest-pinned OCI bundle, never from
        # the tuna-os Flatpak remote (tunaos.org/flatpak), which TunaOS does
        # not use.
        containerfile = text(ROOT / "ohio/Containerfile")
        self.assertRegex(containerfile, r"ARG INSTALLER_OCI_DIGEST=sha256:[0-9a-f]{64}\n")
        self.assertIn('skopeo copy', containerfile)
        self.assertIn('@${INSTALLER_OCI_DIGEST}', containerfile)
        self.assertIn("flatpak build-import-bundle --oci", containerfile)
        self.assertIn("COPY src/installer-app-id /installer-app-id", containerfile)
        body = text(SRC / "install-flatpaks.sh")
        self.assertIn("file:///installer-repo", body)
        self.assertIn("flatpak remote-delete --system --force ohio-installer-local", body)
        for path in [ROOT / "ohio/Containerfile", *sorted(p for p in SRC.rglob("*") if p.is_file())]:
            body = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("tunaos.org/flatpak", body, path)
            self.assertNotIn("tuna-os.flatpakrepo", body, path)

    def test_installer_pin_asks_for_a_passphrase_with_secure_boot_off(self):
        # tuna-os/ohio#590, the Secure Boot off fix: gnome-x86_64 built from
        # tuna-os/installer d3f3d5ab07d5ca0c68f0472ee4a518a9d4832778. Older
        # bundles preselect automatic disk unlock with Secure Boot off.
        self.assertIn(
            "ARG INSTALLER_OCI_DIGEST=sha256:"
            "224b525bb9a9757a826cbe46082225e1ff348a3a9d2c51005ae7d6e0615e71de\n",
            text(ROOT / "ohio/Containerfile"))

    def test_plain_install_uses_the_gui_recipe(self):
        body = text(ROOT / "scripts/plain-install-qemu.sh")
        self.assertIn("gui-recipe.py", body)
        self.assertNotIn("composeFsBackend", body)

    def test_gui_recipe_check_rejects_the_471_recipe(self):
        spec = importlib.util.spec_from_file_location("gui_recipe", ROOT / "scripts/gui-recipe.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        entry = json.loads(text(SRC / "etc/bootc-installer/images.json"))["images"][0]
        media = {"image": entry["imgref"], "targetImgref": entry["imgref"]}
        good = {
            "image": entry["imgref"], "targetImgref": entry["imgref"],
            "composeFsBackend": True, "filesystem": "btrfs", "bootloader": "systemd",
            "flatpakVarPath": entry["flatpak_var_path"],
        }
        self.assertEqual(module.recipe_problems(good, {}, entry, media), [])
        broken = {"image": "", "targetImgref": "", "composeFsBackend": False,
                  "filesystem": "xfs", "bootloader": ""}
        self.assertEqual(len(module.recipe_problems(broken, {}, entry, media)), 6)

    def test_ready_marker_is_shared(self):
        self.assertIn(f"ExecStart=/bin/echo {READY}", text(SRC / "configure-live.sh"))
        self.assertIn(READY, text(ROOT / "iso.justfile"))
        self.assertIn(READY, text(WORKFLOWS / "build-iso.yml"))

    def test_volume_label_matches_initramfs_lookup(self):
        self.assertIn(f'LABEL="{LABEL}"', text(SRC / "build-iso.sh"))
        self.assertIn(f'LABEL="{LABEL}"', text(SRC / "dracut/95ohio-isofile/ohio-isofile.sh"))

    def test_live_cmdline_has_no_quiet(self):
        options = [line for line in text(SRC / "build-iso.sh").splitlines()
                   if line.startswith("options ")]
        self.assertEqual(len(options), 1)
        self.assertNotIn(" quiet", options[0])

    def test_payload_ref_is_ohio(self):
        self.assertEqual(text(ROOT / "ohio/payload_ref").strip(), "ghcr.io/tuna-os/ohio:testing")

    def test_catalog_and_branding_name_ohio(self):
        images = json.loads(text(SRC / "etc/bootc-installer/images.json"))
        self.assertEqual(images["default_image"], "ghcr.io/tuna-os/ohio:testing")
        self.assertEqual(images["images"][0]["imgref"], images["default_image"])
        self.assertEqual(images["images"][0]["filesystem"], "btrfs")
        self.assertEqual(images["images"][0]["bootloader"], "systemd")
        self.assertTrue(images["images"][0]["composefs"])
        self.assertEqual(images["images"][0]["flatpak_var_path"], "state/os/default/var")
        branding = json.loads(text(SRC / "etc/bootc-installer/branding.json"))
        self.assertEqual(branding["id"], "ohio")
        recipe = json.loads(text(SRC / "etc/bootc-installer/recipe.json"))
        self.assertEqual(recipe["imgref"], images["default_image"])
        for step in ("welcome", "language", "keyboard", "timezone", "disk", "encryption", "user"):
            self.assertIn(step, recipe["steps"])
        configure = text(SRC / "configure-live.sh")
        self.assertIn("/etc/bootc-installer/recipe.json", configure)
        embed = text(ROOT / "scripts/embed-oci-payload.sh")
        self.assertIn('.imgref = $image', embed)
        self.assertIn('.default_image = $image | .images[0].imgref = $image', embed)

    def test_recipe_workaround_documents_upstream_issue_and_removal(self):
        # AGENTS.md ("Standing order: fix it upstream"): while Ohio ships
        # recipe.json as a workaround, configure-live.sh must state what is
        # wrong, link the upstream issue(s), note that it shadows the bundle's
        # steps (re-check on INSTALLER_OCI_DIGEST bumps), and state the removal
        # condition.
        if not (SRC / "etc/bootc-installer/recipe.json").is_file():
            return
        configure = text(SRC / "configure-live.sh")
        self.assertIn("https://github.com/tuna-os/fisherman/pull/589", configure)
        self.assertIn("live_image", configure)
        self.assertIn("/app/share/bootc-installer/recipe.json", configure)
        self.assertIn("INSTALLER_OCI_DIGEST", configure)
        self.assertIn("Remove when:", configure)
        containerfile = text(ROOT / "ohio/Containerfile")
        self.assertIn("src/etc/bootc-installer/recipe.json", containerfile)

    def test_shared_polkit_action_and_fisherman_path(self):
        body = text(SRC / "configure-live.sh")
        self.assertIn('<action id="org.tunaos.Installer.install">', body)
        self.assertIn("/usr/local/bin/fisherman</annotate>", body)
        # fisherman is the checksum-pinned release the Containerfile stages,
        # not the GNOME installer Flatpak's bundled copy, which cannot install
        # from media-input.json.
        self.assertIn('tar -xzf /tmp/fisherman.tar.gz -C "$(readlink -m /usr/local/bin)" fisherman', body)
        self.assertIn("/usr/local/bin/fisherman --version", body)
        self.assertNotIn("/current/active/files/bin/fisherman", body)
        containerfile = text(ROOT / "ohio/Containerfile")
        self.assertIn('sha256sum -c -', containerfile)
        self.assertIn("COPY --from=fisherman-release /fisherman.tar.gz /tmp/fisherman.tar.gz", containerfile)

    def test_installer_starts_with_the_tuna_session(self):
        body = text(SRC / "configure-live.sh")
        self.assertIn("WantedBy=tuna-session.target", body)
        self.assertIn("tuna-session.target.wants/ohio-live-installer.service", body)
        self.assertIn("AutomaticLogin=${LIVE_USER}", body)
        self.assertIn("FallbackSession=tuna", body)

    def test_live_session_starts_on_the_desktop_not_the_overview(self):
        # Issue #523: in the startup overview the Search entry holds keyboard
        # focus and the installer is only a preview, so Return never reaches
        # it. The compositor skips the overview when the dock is on and
        # disable-overview-on-startup is set.
        body = text(SRC / "configure-live.sh")
        keyfile = re.search(r"99-ohio-live << 'DCONFEOF'\n(.*?)\nDCONFEOF\n", body, re.S)
        live = configparser.ConfigParser()
        live.read_string(keyfile.group(1))
        image = configparser.ConfigParser()
        image.read(ROOT / "files/dconf/09-tuna-dock", encoding="utf-8")
        dock = "org/gnome/shell/extensions/dash-to-dock"
        self.assertEqual(image[dock]["enabled"], "true")
        self.assertEqual(live.get(dock, "disable-overview-on-startup", fallback=None), "true")

    def test_live_session_has_dictation_off(self):
        # The image turns dictation on, which makes the session start Hex and
        # download its speech model. The live user's home is in RAM and is
        # discarded, so that would only take memory from the installer.
        body = text(SRC / "configure-live.sh")
        keyfile = re.search(r"99-ohio-live << 'DCONFEOF'\n(.*?)\nDCONFEOF\n", body, re.S)
        live = configparser.ConfigParser()
        live.read_string(keyfile.group(1))
        self.assertEqual(live.get("org/tuna/dictation", "enabled", fallback=None), "false")

    def test_live_user_skips_initial_setup_and_keyring_prompts(self):
        # Issue #472: liveuser has no password and must not get GNOME Initial
        # Setup's first-login pages or a keyring unlock prompt over the
        # installer. Stamps and unit masks match elements/iso/installer.bst.
        body = text(SRC / "configure-live.sh")
        for stamp in (
            "gnome-initial-setup-done",
            "gnome-initial-setup-ai-assistant-done",
            "gnome-initial-setup-online-accounts-done",
        ):
            self.assertIn(stamp, body)
        self.assertRegex(body, r"\$\{?LIVE_HOME\}?/\.config/")
        for unit in (
            "oo7-daemon.service",
            "oo7-portal.service",
            "gnome-keyring-daemon.service",
            "gnome-keyring-daemon.socket",
            "dbus-org.freedesktop.secrets.service",
        ):
            self.assertIn(unit, body)
        self.assertRegex(
            body,
            r"ln\s+-s[f]?\s+/dev/null\s+['\"]?\$\{?LIVE_HOME\}?/\.config/systemd/user/",
        )

    def test_containerfile_wires_this_targets_dracut_modules(self):
        body = text(ROOT / "ohio/Containerfile")
        self.assertIn("ohio-isofile ohio-plymouth", body)
        for module in ("95ohio-isofile", "96ohio-plymouth"):
            self.assertIn(f"COPY src/dracut/{module}", body)
            self.assertTrue((SRC / "dracut" / module / "module-setup.sh").is_file())

    def test_slow_boot_notice_is_in_the_live_initramfs_only(self):
        # A USB boot shows the splash for minutes; without a word it reads as a
        # hang. The notice goes into the initramfs copy of the theme, never the
        # theme that the installed system uses.
        module = SRC / "dracut" / "96ohio-plymouth"
        theme = ROOT / "files" / "plymouth" / "ohio"
        with tempfile.TemporaryDirectory() as tmp:
            sysroot, initdir = Path(tmp, "sysroot"), Path(tmp, "initrd")
            themes = Path("usr/share/plymouth/themes/ohio")
            shutil.copytree(theme, sysroot / themes)
            (initdir / themes).mkdir(parents=True)
            (sysroot / "usr/share/plymouth/plymouthd.defaults").write_text("Theme=ohio\n")
            subprocess.run(
                ["bash", "-ec",
                 'inst() { cp "$dracutsysrootdir$1" "$initdir$1"; }; . "$moddir/module-setup.sh"; install'],
                env={**os.environ, "dracutsysrootdir": str(sysroot),
                     "initdir": str(initdir), "moddir": str(module)},
                check=True)
            live = text(initdir / themes / "ohio.script")
            self.assertTrue(live.startswith(text(theme / "ohio.script")))
            self.assertIn('Image("live-notice.png")', live)
            self.assertTrue((initdir / themes / "live-notice.png").is_file())
            self.assertEqual(text(sysroot / themes / "ohio.script"), text(theme / "ohio.script"))

    def test_payload_keeps_ohio_install_defaults(self):
        # Ohio ships its own 00-defaults.toml (files/bootc-install); the
        # payload preparation must not overwrite it.
        body = text(ROOT / "scripts/prepare-payload.sh")
        self.assertNotIn("COPY bootc-root-mount.toml /usr/lib/bootc/install/00-defaults.toml", body)
        self.assertIn("/usr/lib/bootc/install/50-live-root-mount.toml", body)

    def test_single_root_justfile_imports_iso_recipes(self):
        names = {p.name for p in ROOT.iterdir()}
        self.assertIn("Justfile", names)
        self.assertNotIn("justfile", names)
        self.assertIn('import "iso.justfile"', text(ROOT / "Justfile"))

    def test_gitignore_keeps_target_files(self):
        tracked = ["ohio/Containerfile", "ohio/payload_ref", "ohio/src/flatpaks"]
        result = subprocess.run(["git", "check-ignore", "--no-index", *tracked],
                                cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(result.stdout.strip(), "", f"ignored: {result.stdout}")

    def test_iso_workflows_never_use_r2(self):
        # No R2 anywhere: the ISO stays in GitHub Actions, and user media comes
        # from ghcr.io (browser builder, Escape Hatch, installer image).
        for name in ("build-iso.yml", "promote-stable.yml"):
            body = text(WORKFLOWS / name)
            for word in ("rclone", "R2_", "secrets: inherit"):
                self.assertNotIn(word, body, f"{name}: {word}")
        # A merge from Dakota must not bring its pull request ISO upload back.
        for path in sorted(WORKFLOWS.glob("*.yml")):
            body = text(path)
            for word in ("secrets.R2_", "upload-iso"):
                self.assertNotIn(word, body, f"{path.name}: {word}")
        body = text(WORKFLOWS / "build-iso.yml")
        # The bundle is made from the ISO before it is kept as an artifact.
        self.assertLess(body.index("- name: Sign ISO"), body.index("- name: Upload ISO as artifact"))
        self.assertLess(body.index("- name: Boot verification"), body.index("- name: Upload ISO as artifact"))
        self.assertIn("ghcr\\.io/tuna-os/ohio(-nvidia)?@sha256:", body)
        self.assertIn('"$PINNED" == "${IMAGE_NVIDIA}@"*', body)

    def test_iso_signer_requirements_are_hash_pinned(self):
        # build-iso.yml installs the signer in the job that holds the OIDC
        # token. A --hash on every requirement makes pip refuse
        # any file, and any dependency, that this file does not list.
        body = text(ROOT / ".github/requirements-sigstore.txt").replace("\\\n", " ")
        reqs = [line for line in body.splitlines() if line.strip() and not line.startswith("#")]
        self.assertTrue(reqs)
        for req in reqs:
            self.assertRegex(req, r"^[A-Za-z0-9_.-]+==\S+( +--hash=sha256:[0-9a-f]{64})+$")
        self.assertIn("-r .github/requirements-sigstore.txt", text(WORKFLOWS / "build-iso.yml"))

    def test_workflow_actions_are_pinned(self):
        # Every workflow Ohio runs. The Dakota workflows it keeps disabled use
        # projectbluefin's managed @v1 tags.
        for name in ("build-iso.yml", "build-ohio.yml",
                     "promote-stable.yml", "rollback-stable.yml",
                     "test-luks-install.yml", "test-plain-install.yml",
                     "track-bst-sources.yml", "test.yml", "codeql.yml",
                     "track-tuna-desktop.yml", "scorecard.yml",
                     "vulnerability-scan.yml"):
            for match in re.finditer(r"uses:\s*([^\s#]+)", text(WORKFLOWS / name)):
                ref = match.group(1)
                if ref.startswith("./"):
                    continue
                self.assertRegex(ref, r"@[0-9a-f]{40}$", f"{name}: {ref}")


if __name__ == "__main__":
    unittest.main()
