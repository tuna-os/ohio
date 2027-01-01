"""Passkeys in browsers: what links credentialsd, its host program and Zen."""

import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "/usr/libexec/tuna-passkey-host"


def read(path: str) -> str:
    return (ROOT / path).read_text()


class PasskeyTests(unittest.TestCase):
    def test_credentialsd_trusts_the_path_the_host_is_installed_at(self):
        patch = read("patches/credentialsd/0002-gateway-Trust-Tuna-s-native-messaging-host.patch")
        added = "\n".join(line for line in patch.splitlines() if line.startswith("+"))
        self.assertIn(f'"{HOST}"', added)
        self.assertIn(
            f'"%{{install-root}}{HOST.replace("/usr", "%{prefix}", 1)}"',
            read("elements/tuna/tuna-desktop.bst"),
        )

    def test_the_crates_match_the_patched_lock_file(self):
        element = read("elements/tuna/credentialsd.bst")
        # 0001 removes these from Cargo.lock; the offline build fails without the rest.
        for crate in ("nfc1", "nfc1-sys", "bindgen"):
            self.assertNotIn(f"name: {crate}\n", element)
        self.assertLess(element.index("kind: patch_queue"), element.index("kind: cargo2"))

    def test_nothing_turns_the_add_on_on(self):
        self.assertIn("-Dfeature_web_extension=disabled", read("elements/tuna/credentialsd.bst"))
        for path in [*ROOT.glob("elements/**/*.bst"), *ROOT.glob("files/tuna/zen/*")]:
            self.assertNotIn("credentialsd-helper@", path.read_text(), path)

    def test_zen_gets_the_preference_and_the_permission(self):
        element = read("elements/tuna/zen-native-messaging.bst")
        steps = re.split(r"^  - ", element.split("  install-commands:\n")[1], flags=re.M)[1:]
        with tempfile.TemporaryDirectory() as root:
            for step in steps:
                step = textwrap.dedent(("    " + step.removeprefix("|\n").lstrip()))
                for name, value in {
                    "install-root": root, "datadir": "/usr/share", "indep-libdir": "/usr/lib",
                    "arch": "x86_64", "zen": "app.zen_browser.zen",
                }.items():
                    step = step.replace(f"%{{{name}}}", value)
                self.assertNotIn("%{", step)
                subprocess.run(["sh", "-e", "-c", step], cwd=ROOT / "files/tuna/zen", check=True)
            links = {}
            for line in Path(root, "usr/lib/tmpfiles.d/zen-flatpak.conf").read_text().splitlines():
                kind, link, *_, target = line.split()
                links[link] = (kind, Path(root + target))
            kind, config = links["/var/lib/flatpak/extension/app.zen_browser.zen.systemconfig/x86_64/stable"]
            self.assertEqual(kind, "L+")
            self.assertIn("native-messaging-proxy\", 2)", (config / "defaults/pref/99-ohio.js").read_text())
            # "L" leaves a person's own override alone.
            kind, override = links["/var/lib/flatpak/overrides/app.zen_browser.zen"]
            self.assertEqual(kind, "L")
            self.assertIn("org.freedesktop.NativeMessagingProxy=talk", override.read_text())


if __name__ == "__main__":
    unittest.main()
