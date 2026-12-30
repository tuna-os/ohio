#!/usr/bin/env python3
"""Source checks for Ohio's TunaOS branding and its default terminal.

These read the files the image is built from; the installed-image proof is
scripts/branding-proof.sh, run by test-plain-install.yml.
"""

from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "files/tuna/branding"
GENERATED = ROOT / "files/branding/generated"


def branding_env() -> dict[str, str]:
    """tunaos.toml's values, as scripts/render-branding.sh rendered them."""
    out = subprocess.run(["bash", "-c", f'set -a; . "{GENERATED}/branding.env"; env -0'],
                         check=True, capture_output=True, text=True).stdout
    return dict(item.split("=", 1) for item in out.split("\0") if "=" in item)
WALLPAPER_URI = "'file:///usr/share/backgrounds/tunaos/tunaos-default.jpg'"
# tuna-os/tunaOS docs/branding/anime-wallpapers.json, albacore's jpeg_sha256.
ALBACORE_SHA256 = "01f96d5dfba7c2570937eadc71de12388ca11ddf927031786fdbfb0d7b48ea2c"


def fastfetch_config() -> dict:
    text = (GENERATED / "rootfs/etc/xdg/fastfetch/config.jsonc").read_text()
    return json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE))


def fastfetch_output() -> str:
    """The os and custom lines `fastfetch --pipe -l none` prints for the rendered config."""
    config = fastfetch_config()
    pretty = re.search(r'(?m)^PRETTY_NAME="?(.*?)"?$', (GENERATED / "os-release").read_text())[1]
    return "\n".join(
        m["key"] + config["display"]["separator"] + m["format"].replace("{pretty-name}", pretty)
        for m in config["modules"] if isinstance(m, dict) and m["type"] in ("os", "custom"))


def element(name: str) -> str:
    # Plain text: CI's Python has no YAML parser, and these are substring checks.
    return (ROOT / "elements" / name).read_text()


def override_keys() -> dict[tuple[str, str], str]:
    keys, section = {}, None
    for line in (BRANDING / "zz2-ohio-branding.gschema.override").read_text().splitlines():
        if line.startswith("["):
            section = line.strip("[]")
        elif "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            keys[(section, key)] = value
    return keys


class BrandingSourceTests(unittest.TestCase):
    def test_image_ships_tunaos_branding_and_blueshell_not_bluefin_art_or_ghostty(self):
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        for wanted in ("tuna/branding.bst", "tuna/blueshell.bst", "tuna/gnome-shell-schemas.bst"):
            self.assertIn(f"  - {wanted}", deps)
        for gone in ("bluefin/ghostty.bst", "bluefin/wallpapers.bst", "bluefin/wallpaper-month.bst"):
            self.assertNotIn(gone, deps)
        self.assertFalse((ROOT / "elements/bluefin/wallpapers.bst").exists())
        self.assertFalse((ROOT / "files/wallpaper-month").exists())

    def test_stale_bluefin_wallpaper_timer_and_keyring_launchers_are_neutralised(self):
        text = element("tuna/branding.bst")
        for unit in ("bluefin-dynamic-wallpaper.timer", "bluefin-dynamic-wallpaper.service"):
            self.assertIn(unit, text)
        self.assertIn("ln -sf /dev/null", text)
        for launcher in ("gnome-keyring-secrets", "gnome-keyring-pkcs11"):
            self.assertIn(launcher, text)
            desktop = (BRANDING / f"{launcher}.desktop").read_text()
            self.assertIn("\nHidden=true\n", desktop)

    def test_wallpaper_is_tunaos_albacore_art_pinned_by_its_record_checksum(self):
        text = element("tuna/branding.bst")
        self.assertEqual(text.count("- kind: remote"), 1)
        self.assertRegex(text, r"\n  url: github-raw:tuna-os/tunaOS/[0-9a-f]{40}/system_files/"
                         r"usr/share/backgrounds/tunaos/albacore\.jpg\n  ref: " + ALBACORE_SHA256 + "\n")

    def test_defaults_name_the_wallpaper_accent_and_terminal(self):
        keys = override_keys()
        self.assertEqual(keys[("org.gnome.desktop.background", "picture-uri")], WALLPAPER_URI)
        self.assertEqual(keys[("org.gnome.desktop.background", "picture-uri-dark")], WALLPAPER_URI)
        self.assertEqual(keys[("org.gnome.desktop.screensaver", "picture-uri")], WALLPAPER_URI)
        # The accent is tunaos.toml's, in the rendered override that sorts
        # before this one; this file no longer sets it.
        self.assertNotIn(("org.gnome.desktop.interface", "accent-color"), keys)
        accent = GENERATED / "rootfs/usr/share/glib-2.0/schemas/zz1-tunaos-ohio-accent.gschema.override"
        self.assertIn(f"accent-color='{branding_env()['SIBLING_GNOME_ACCENT']}'", accent.read_text())
        self.assertLess("zz1-bluefin-gdm.gschema.override", accent.name)
        self.assertLess(accent.name, "zz2-ohio-branding.gschema.override")
        self.assertEqual(keys[("org.gnome.desktop.default-applications.terminal", "exec")],
                         "'xdg-terminal-exec'")
        self.assertIn("'org.tunaos.blueshell.desktop'", keys[("org.gnome.shell", "favorite-apps")])
        # Sorted after common's zz0/zz1 overrides, so these values win.
        self.assertLess("zz1-bluefin-gdm.gschema.override", "zz2-ohio-branding.gschema.override")

    def test_terminal_lists_and_keybindings_launch_blueshell(self):
        entries = [line for line in (BRANDING / "xdg-terminals.list").read_text().splitlines()
                   if line and not line.startswith("#")]
        self.assertEqual(entries, ["org.tunaos.blueshell.desktop"])
        install = element("tuna/branding.bst")
        self.assertIn("tuna-xdg-terminals.list gnome-xdg-terminals.list", install)
        self.assertIn('"%{install-root}%{sysconfdir}/xdg/xdg-terminals.list"', install)
        common = element("bluefin/common.bst")
        self.assertIn("xdg-terminal-exec/gnome-xdg-terminals.list", common)
        keybindings = (ROOT / "files/dconf/06-dakota-keybindings").read_text()
        self.assertEqual(keybindings.count("command='/usr/bin/xdg-terminal-exec'"), 2)

    def test_common_launchers_do_not_say_bluefin(self):
        name = "0015-desktop-entries-ohio.patch"
        self.assertIn(f"path: patches/common/{name}\n", element("bluefin/common.bst"))
        patch = (ROOT / "patches/common" / name).read_text()
        # The patched side (context and added lines) of each launcher's hunks.
        for launcher, keys in (("shared/usr/share/applications/io.projectbluefin.chairlift.desktop",
                                ("Name", "Comment", "Keywords")),
                               ("bluefin/usr/share/applications/bluefin-help.desktop",
                                ("Name", "Comment"))):
            body = patch.split(f"+++ b/system_files/{launcher}\n")[1].split("\ndiff --git ")[0]
            entries = dict(line[1:].split("=", 1) for line in body.splitlines()
                           if line.startswith((" ", "+")) and "=" in line)
            for key in keys:
                self.assertNotIn("Bluefin", entries[key], f"{launcher}: {key}")

    def test_blueshell_is_a_preinstalled_flatpak_not_built_into_the_image(self):
        install = element("tuna/blueshell.bst")
        self.assertIn("  path: files/tuna/blueshell\n", install)
        self.assertIn("org.tunaos.blueshell.preinstall", install)
        self.assertIn("'/usr/bin/flatpak', 'run', 'org.tunaos.blueshell'", install)
        self.assertIn("nautilus-python/extensions/ghostty.py", install)
        self.assertNotIn("github_files:tuna-os/blueshell/archive", install)
        self.assertNotIn("zig build", install)
        preinstall = (ROOT / "files/tuna/blueshell/org.tunaos.blueshell.preinstall").read_text()
        self.assertIn("[Flatpak Preinstall org.tunaos.blueshell]", preinstall)
        self.assertIn("Branch=stable", preinstall)
        self.assertIn("FlatPark", preinstall)

    def test_fastfetch_is_tunaos_layout_without_bluefin_aliases(self):
        env = branding_env()
        config = fastfetch_config()
        self.assertEqual(config["logo"]["source"], f"/usr/share/tunaos/fastfetch/{env['SIBLING_ID']}.txt")
        self.assertEqual(config["logo"]["color"]["1"], "38;2;" + env["SIBLING_ACCENT_RGB"].replace(",", ";"))
        system = next(m for m in config["modules"] if isinstance(m, dict) and m["type"] == "os")
        self.assertIn(f"part of {env['TUNAOS_PROJECT_NAME']}", system["format"])
        install = element("tuna/branding.bst")
        self.assertIn("path: files/branding/generated/rootfs", install)
        self.assertIn('cp -a generated/. "%{install-root}/"', install)
        common = element("bluefin/common.bst")
        for alias in ("profile.d/ublue-fastfetch.sh", "vendor_conf.d/ublue-fastfetch.fish",
                      "%{bindir}/ublue-fastfetch"):
            self.assertIn(alias, common)
        self.assertNotIn("alias fastfetch", (GENERATED / "rootfs/etc/profile.d/tunaos-fastfetch.sh").read_text())

    def test_boot_splash_is_ohio_branded_and_carried_by_the_initramfs(self):
        # `splash` (never `quiet`: CI's serial assertions read the boot text).
        self.assertIn("  - tuna/splash-kargs.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        kargs = element("tuna/splash-kargs.bst")
        self.assertIn('kargs = ["splash"]', kargs)
        self.assertNotIn('"quiet"', kargs)
        # Ohio draws its own theme with two-step. The theme element replaces GNOME OS's Plymouth theme in
        # the junction, so the initramfs, which includes that element,
        # carries it.
        defaults = (GENERATED / "rootfs/usr/share/plymouth/plymouthd.defaults").read_text()
        self.assertIn(f"Theme={branding_env()['SIBLING_PLYMOUTH']}\n", defaults)
        theme = element("bluefin/plymouth-bluefin-theme.bst")
        self.assertIn("path: files/branding/generated/rootfs/usr/share/plymouth/plymouthd.defaults", theme)
        self.assertIn('ohio-boot-logo.png "%{install-root}%{datadir}/plymouth/themes/spinner/watermark.png"', theme)
        self.assertIn("gnomeos-deps/plymouth-gnome-theme.bst: bluefin/plymouth-bluefin-theme.bst",
                      (ROOT / "elements/gnome-build-meta.bst").read_text())
        self.assertEqual((ROOT / "files/plymouth/ohio-boot-logo.png").read_bytes(),
                         (BRANDING / "ohio-boot-logo.png").read_bytes())

    def test_boot_theme_can_ask_for_the_passphrase(self):
        name = branding_env()["SIBLING_PLYMOUTH"]
        theme_dir = ROOT / "files/plymouth" / name
        config = (theme_dir / f"{name}.plymouth").read_text()
        self.assertIn("ModuleName=script\n", config)
        self.assertIn(f"ImageDir=/usr/share/plymouth/themes/{name}\n", config)
        script = (theme_dir / f"{name}.script").read_text()
        for hook in ("SetDisplayPasswordFunction", "SetDisplayQuestionFunction",
                     "SetDisplayNormalFunction", "SetDisplayMessageFunction"):
            self.assertIn(f"Plymouth.{hook}(", script)
        images = re.findall(r'Image\("([a-z0-9-]+\.png)"\)', script)
        self.assertIn("entry.png", images)
        for image in images:
            self.assertTrue((theme_dir / image).is_file(), image)
        self.assertIn(f"themes/{name}\" {name}/*", element("bluefin/plymouth-bluefin-theme.bst"))
        # A keyboard that went away with a screen must not be asked for Caps Lock.
        self.assertEqual(script.count("GetCapslockState"), 1)
        self.assertIn("!global.screens_changed)\n      global.capslock.sprite.SetOpacity(Plymouth.GetCapslockState());",
                      script)
        # gnome-build-meta's initramfs copies bgrt and two-step only; without
        # this patch the passphrase prompt would be text.
        patch = (ROOT / "patches/gnome-build-meta/0111-initramfs-selected-plymouth-theme.patch").read_text()
        self.assertIn('+            install_files "/usr/share/plymouth/themes/${theme}"/*', patch)
        self.assertIn('install_file "/usr/lib/${multiarch}/plymouth/${plugin}.so"', patch)

    def test_bluetooth_ertm_karg_overrides_retained_legacy_value(self):
        # bluetooth.disable_ertm=0 (the kernel default) so a retained legacy
        # =1 from an earlier deployment cannot make bluetoothd fail its
        # L2CAP listeners with EINVAL (tuna-os/ohio#168).
        self.assertIn("  - tuna/bluetooth-kargs.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        kargs = element("tuna/bluetooth-kargs.bst")
        self.assertIn('kargs = ["bluetooth.disable_ertm=0"]', kargs)
        self.assertIn("/usr/lib/bootc/kargs.d/31-bluetooth.toml", kargs)
        self.assertNotIn('kargs = ["bluetooth.disable_ertm=1"]', kargs)

    def test_boot_waits_at_the_passphrase_prompt(self):
        # The 90 s default device timeout drops an encrypted boot to emergency
        # mode while the passphrase is still being typed (tuna-os/ohio#491).
        # Not rootflags=: fisherman replaces those in the installed entries.
        self.assertIn("  - tuna/unlock-wait-kargs.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        kargs = element("tuna/unlock-wait-kargs.bst")
        self.assertIn('kargs = ["systemd.default_device_timeout_sec=infinity"]', kargs)
        # systemd has no rd. variant of this option and ignores the prefixed name.
        self.assertNotIn("rd.systemd.default_device_timeout_sec", kargs)
        self.assertIn("/usr/lib/bootc/kargs.d/30-unlock-wait.toml", kargs)

    def test_setup_welcome_and_greeter_show_ohios_mark(self):
        # Initial Setup and the Tuna Desktop welcome look LOGO up in the icon
        # theme, which wins over pixmaps; tunaOS renders its fish there (#489).
        # Run the element's own install commands and compare what they leave.
        env = branding_env()
        block = element("tuna/branding.bst").split("  install-commands:\n")[1]
        script = "set -e\n" + "".join(
            line[4:] + "\n" for line in block.splitlines() if line.startswith("    "))
        with tempfile.TemporaryDirectory() as tmp:
            work, root = Path(tmp) / "work", Path(tmp) / "root"
            shutil.copytree(BRANDING, work)
            shutil.copytree(GENERATED / "rootfs", work / "generated", symlinks=True)
            (work / "albacore.jpg").touch()
            for key, value in (("install-root", str(root)), ("datadir", "/usr/share"),
                               ("sysconfdir", "/etc")):
                script = script.replace("%{" + key + "}", value)
            subprocess.run(["bash", "-c", script], cwd=work, check=True)
            logo, mark = env["TUNAOS_PROJECT_ID"], (BRANDING / "ohio.svg").read_bytes()
            for path in (f"icons/hicolor/scalable/apps/{logo}.svg", f"pixmaps/{logo}.svg"):
                self.assertEqual((root / "usr/share" / path).read_bytes(), mark, path)
        # The greeter's wordmark is the lettermark with the same mark.
        self.assertIn("ohio-gdm-wordmark.svg'", element("bluefin/common.bst"))

    def test_os_release_names_no_other_project(self):
        text = (ROOT / "include/os-release.yml").read_text()
        self.assertNotIn("projectbluefin", text)
        self.assertNotIn('variant="Bluefin', text)
        self.assertIn("path: files/branding/generated/os-release", text)
        rendered = (GENERATED / "os-release").read_text()
        env = branding_env()
        self.assertIn(f'NAME="{env["SIBLING_NAME"]}"\n', rendered)
        self.assertIn(f'LOGO="{env["TUNAOS_PROJECT_ID"]}"\n', rendered)
        self.assertIn("ANSI_COLOR=", rendered)

    def test_no_hand_written_branding(self):
        result = subprocess.run(["bash", str(ROOT / "scripts/check-branding-hardcodes.sh")],
                                check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipIf(os.environ.get("OHIO_OFFLINE") == "1", "fetches the pinned tunaOS commit")
    def test_generated_branding_matches_the_pinned_config(self):
        result = subprocess.run(["bash", str(ROOT / "scripts/render-branding.sh"), "--check"],
                                check=False, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_the_pin_is_renovate_tracked(self):
        pin = (ROOT / "branding/tunaos.pin").read_text()
        self.assertRegex(pin, r"(?m)^TUNAOS_COMMIT=[0-9a-f]{40}$")
        self.assertIn("/^branding/tunaos\\\\.pin$/", (ROOT / "renovate.json").read_text())


class RuntimeCheckTests(unittest.TestCase):
    """The rendered verify-sibling-branding over a fixture root (tuna-os/ohio#157)."""

    BOOTED, OLD = "a" * 128, "b" * 128
    GENERIC_BANNER = "\\S\nKernel \\r on \\m (\\l)\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.bin = Path(tmp.name) / "root", Path(tmp.name) / "bin"
        self.env = branding_env()
        shutil.copytree(GENERATED / "rootfs", self.root)
        self.bin.mkdir()
        self.write("usr/lib/os-release", (GENERATED / "os-release").read_text())
        self.write("usr/share/factory/etc/issue", self.GENERIC_BANNER)
        self.write("proc/sys/kernel/hostname", self.env["SIBLING_DEFAULT_HOSTNAME"] + "\n")
        self.write("proc/cmdline", f"rw composefs={self.BOOTED}\n")
        self.mounts(("/", "erofs"), ("/boot/efi", "vfat"))
        theme = self.env["SIBLING_PLYMOUTH"]
        self.write(f"usr/share/plymouth/themes/{theme}/{theme}.plymouth", "")
        for icons in ("icons/hicolor/scalable/apps", "pixmaps"):
            self.write(f"usr/share/{icons}/{self.env['TUNAOS_PROJECT_ID']}.svg", "")
        self.stub("fastfetch", fastfetch_output())
        self.bootc_status(rollback=True)
        self.booted_entry = self.entry("boot/efi", "new", self.env["SIBLING_NAME"], self.BOOTED)

    def write(self, path: str, text: str) -> Path:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def stub(self, name: str, output: str) -> None:
        (self.bin / name).write_text(f"#!/bin/sh\ncat <<'EOF'\n{output}\nEOF\n")
        (self.bin / name).chmod(0o755)

    def bootc_status(self, rollback: bool) -> None:
        self.stub("bootc", json.dumps({"status": {
            "booted": {"composefs": {"verity": self.BOOTED}}, "staged": None,
            "rollback": {"composefs": {"verity": self.OLD}} if rollback else None}}))

    def mounts(self, *mounts: tuple[str, str]) -> None:
        self.write("proc/self/mountinfo", "".join(
            f"{n} 1 8:{n} / {point} rw,relatime shared:{n} - {fstype} /dev/sda{n} rw\n"
            for n, (point, fstype) in enumerate(mounts, 1)))

    def entry(self, boot: str, name: str, title: str, verity: str) -> Path:
        return self.write(f"{boot}/loader/entries/{name}.conf",
                          f"title {title}\noptions rw composefs={verity}\n")

    def verdict(self) -> str:
        script = self.root / "usr/libexec/tunaos/verify-sibling-branding"
        result = subprocess.run(["bash", str(script)], check=False, capture_output=True, text=True,
                                env={**os.environ, "SIBLING_BRANDING_ROOT": str(self.root),
                                     "PATH": f"{self.bin}:{os.environ['PATH']}"})
        verdict = result.stdout.splitlines()[-1]
        self.assertEqual(result.returncode, 0 if "TUNAOS_BRANDING_OK" in verdict else 1,
                         result.stdout + result.stderr)
        return verdict

    def test_iso_gate_prints_every_failing_check_in_full(self):
        # tuna-os/ohio#495. The unit writes to journal+console, so every line
        # on the serial console carries a prefix.
        self.write("proc/sys/kernel/hostname", "localhost\n")
        self.entry("boot/efi", "new", "Bluefin " + "x" * 300, self.BOOTED)
        self.stub("fastfetch", "nothing % useful")
        report = subprocess.run(
            ["bash", str(self.root / "usr/libexec/tunaos/verify-sibling-branding")],
            check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={**os.environ, "SIBLING_BRANDING_ROOT": str(self.root),
                 "PATH": f"{self.bin}:{os.environ['PATH']}"}).stdout.splitlines()
        console = [f"[   42.{n:06}] verify-sibling-branding[812]: {line}"
                   for n, line in enumerate(report)]
        # Later boot messages and passing lines must not push a failure out.
        console += [f"[   43.000000] x[1]:   ok: [filler] {n}" for n in range(40)]
        serial = self.write("serial.log", "".join(f"{line}\r\n" for line in console))

        workflow = (ROOT / ".github/workflows/build-iso.yml").read_text()
        section = workflow[workflow.index("          # The booted system must show the brand"):]
        section = textwrap.dedent(section[:section.index("\n      - name:")])
        self.stub("sudo", "")
        (self.bin / "sudo").write_text('#!/bin/sh\nexec "$@"\n')
        result = subprocess.run(
            ["bash", "-e", "-c", section.replace("/tmp/serial.log", str(serial))],
            check=False, capture_output=True, text=True, timeout=60,
            env={**os.environ, "GITHUB_EVENT_NAME": "workflow_call",
                 "PATH": f"{self.bin}:{os.environ['PATH']}"})

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        failures = [line.strip() for line in report if line.strip().startswith("FAIL: [")]
        self.assertEqual(len(failures), 3, report)
        annotation = [line for line in result.stdout.splitlines() if line.startswith("::error::")]
        self.assertEqual(len(annotation), 1, result.stdout)
        for failure in [report[-1], *failures]:
            self.assertIn(failure, result.stdout.replace("\r", ""))
            self.assertIn(failure.replace("%", "%25"), annotation[0])

    def assert_failed(self, checks: str) -> None:
        self.assertRegex(self.verdict(), rf"^TUNAOS_BRANDING_FAIL .* failed={re.escape(checks)}$")

    def test_switched_machine_passes_and_keeps_the_old_deployment(self):
        issue = self.write("etc/issue", self.GENERIC_BANNER)
        old = self.entry("boot/efi", "old", "Bluefin", self.OLD)
        before = old.read_text()
        self.assertIn("TUNAOS_BRANDING_OK", self.verdict())
        self.assertEqual(old.read_text(), before)
        self.assertEqual(issue.read_text(), self.GENERIC_BANNER)

    def test_fastfetch_without_the_base_or_the_project_fails(self):
        output = fastfetch_output()
        for gone in (self.env["SIBLING_BASE"], f"part of {self.env['TUNAOS_PROJECT_NAME']}"):
            with self.subTest(missing=gone):
                self.assertIn(gone, output)
                self.stub("fastfetch", output.replace(gone, ""))
                self.assert_failed("fastfetch")

    def ostree_entry_only(self) -> None:
        shutil.rmtree(self.root / "boot/efi")
        self.write("boot/loader/entries/ostree-1.conf",
                   "title Bluefin\noptions rw ostree=/ostree/boot.0/default/c/0\n")

    def test_ostree_switch_with_an_unmounted_esp_passes(self):
        self.ostree_entry_only()
        # An automount that has not mounted the ESP is not a mounted ESP.
        for mounts in ([("/", "erofs"), ("/boot", "ext4")],
                       [("/", "erofs"), ("/boot", "ext4"), ("/efi", "autofs")]):
            with self.subTest(mounts=mounts):
                self.mounts(*mounts)
                self.assertRegex(self.verdict(), r"^TUNAOS_BRANDING_OK .* skipped=1$")

    def test_a_missing_booted_entry_fails_when_the_esp_is_mounted(self):
        self.ostree_entry_only()
        for point in ("/boot", "/efi", "/boot/efi"):
            with self.subTest(esp=point):
                self.mounts(("/", "erofs"), (point, "vfat"))
                self.assert_failed("boot.bls")

    def test_a_missing_booted_entry_fails_when_the_mounts_are_unknown(self):
        self.ostree_entry_only()
        (self.root / "proc/self/mountinfo").unlink()
        self.assert_failed("boot.bls")

    def test_an_unrecognised_entry_on_an_esp_at_boot_fails(self):
        shutil.rmtree(self.root / "boot/efi")
        self.mounts(("/", "erofs"), ("/boot", "vfat"))
        self.write("boot/loader/entries/new.conf", f"title {self.env['SIBLING_NAME']}\noptions rw\n")
        self.assert_failed("boot.bls")

    def test_a_mounted_esp_without_entries_fails_except_on_live_media(self):
        self.booted_entry.unlink()
        self.assert_failed("boot.bls")
        self.write("boot/efi/loader/entries/bootc-migrate-rollback.conf", "title Bluefin\n")
        self.assert_failed("boot.bls")
        self.write("proc/cmdline", f"dakota.live composefs={self.BOOTED}\n")
        self.assertRegex(self.verdict(), r"^TUNAOS_BRANDING_OK .* skipped=1$")

    def test_no_entries_on_an_unmounted_esp_is_skipped(self):
        self.booted_entry.unlink()
        self.mounts(("/", "erofs"))
        self.assertRegex(self.verdict(), r"^TUNAOS_BRANDING_OK .* skipped=1$")

    def test_no_entries_fails_when_the_mounts_are_unknown_except_on_live_media(self):
        self.booted_entry.unlink()
        mountinfo = self.root / "proc/self/mountinfo"
        # /proc/self/mountinfo always lists "/": a file without it was not read whole.
        for text in (None, "", "1 1 8:1 / /boot rw,relatime shared:1 - ext4 /dev/sda1 rw\n"):
            with self.subTest(mountinfo=text):
                self.write("proc/cmdline", f"rw composefs={self.BOOTED}\n")
                mountinfo.unlink(missing_ok=True) if text is None else mountinfo.write_text(text)
                self.assert_failed("boot.bls")
                self.write("proc/cmdline", f"dakota.live composefs={self.BOOTED}\n")
                self.assertRegex(self.verdict(), r"^TUNAOS_BRANDING_OK .* skipped=1$")

    def test_no_entries_fails_when_the_booted_deployment_is_not_composefs(self):
        self.booted_entry.unlink()
        self.stub("bootc", "")
        for cmdline in ("rw ostree=/ostree/boot.0/default/c/0\n", "rw\n"):
            with self.subTest(cmdline=cmdline):
                self.write("proc/cmdline", cmdline)
                self.assert_failed("boot.bls")

    def test_generic_banner_fails_on_fresh_installs_and_live_media(self):
        self.assertIn("TUNAOS_BRANDING_OK", self.verdict())
        self.write("etc/issue", self.GENERIC_BANNER)
        self.bootc_status(rollback=False)
        self.assert_failed("issue")
        self.bootc_status(rollback=True)
        self.write("proc/cmdline", f"dakota.live composefs={self.BOOTED}\n")
        self.assert_failed("issue")

    def test_a_wrong_title_on_the_booted_entry_still_fails(self):
        self.entry("boot/efi", "new", "Bluefin", self.BOOTED)
        self.assert_failed("boot.bls")

    def test_installed_proof_reads_the_root_only_esp(self):
        # systemd mounts the ESP for root only, and the proof's ssh user is
        # not root: run the proof's own contract section against such an ESP.
        proof = (ROOT / "scripts/branding-proof.sh").read_text()
        section = proof[proof.index("# The image's own branding contract"):]
        section = section[:section.index('\nif [ "$fails"')]
        section = section.replace("/usr/libexec/tunaos/", f"{self.root}/usr/libexec/tunaos/")
        loader = self.root / "boot/efi/loader"
        loader.chmod(0)
        self.addCleanup(loader.chmod, 0o755)
        # Root reads it: the stub opens the directory, then runs the command.
        self.stub("sudo", "")
        (self.bin / "sudo").write_text(
            f'#!/bin/sh\n[ "$1" = -n ] || exit 1\nshift\nchmod 755 "{loader}"\nexec "$@"\n')
        result = subprocess.run(
            ["bash", "-uo", "pipefail", "-c",
             'fails=0\nok() { echo "ok: $*"; }\nfail() { echo "FAIL: $*"; fails=$((fails + 1)); }\n'
             + section + '\necho "fails=$fails"'],
            check=False, capture_output=True, text=True, timeout=60,
            env={**os.environ, "SIBLING_BRANDING_ROOT": str(self.root),
                 "PATH": f"{self.bin}:{os.environ['PATH']}"})
        self.assertIn("fails=0", result.stdout, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
