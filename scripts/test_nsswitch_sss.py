#!/usr/bin/env python3
"""Exercise bluefin/nsswitch-sss.bst against a staged systemd factory config."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/nsswitch-sss.bst"


def _install_commands() -> str:
    text = ELEMENT.read_text()
    match = re.search(
        r"(?m)^  install-commands:\n  - \|\n((?:^    .*\n|^ *\n)+)",
        text,
    )
    if match is None:
        raise AssertionError("element has no install-commands block")
    return textwrap.dedent(match.group(1))


def _build_depends() -> list[str]:
    match = re.search(r"(?m)^build-depends:\n((?:^- .*\n|^ *#.*\n)+)", ELEMENT.read_text())
    if match is None:
        raise AssertionError("element has no build-depends block")
    return re.findall(r"(?m)^- (\S+)", match.group(1))


class NsswitchSssTests(unittest.TestCase):
    def test_build_depends_stage_the_tools_the_commands_call(self) -> None:
        # The other tests run with the host's PATH, so they cannot notice a
        # tool that is missing from the build sandbox.
        depends = _build_depends()
        self.assertIn("freedesktop-sdk.bst:components/grep.bst", depends)
        self.assertIn("freedesktop-sdk.bst:components/sed.bst", depends)

    def test_unexpected_factory_format_names_database_and_prints_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory = root / "share/factory/etc/nsswitch.conf"
            factory.parent.mkdir(parents=True)
            factory.write_text("passwd: files\ngroup: compat\nshadow: files\n")
            commands = (
                _install_commands()
                .replace("%{datadir}", str(root / "share"))
                .replace("%{install-root}", str(root / "image"))
                .replace("%{sysconfdir}", "/etc")
            )
            result = subprocess.run(
                ["bash", "-eu", "-c", commands],
                cwd=root,
                env={"PATH": os.environ["PATH"]},
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("group lacks 'files sss'", result.stderr)
            self.assertIn("group: compat\n", result.stderr)

    def test_unexpected_factory_hosts_line_fails_the_build(self) -> None:
        for hosts in (
            "files dns",
            "mymachines resolve [!UNAVAIL=return] myhostname dns",
            "mymachines resolve [!UNAVAIL=return] files dns",
        ):
            with self.subTest(hosts), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                factory = root / "share/factory/etc/nsswitch.conf"
                factory.parent.mkdir(parents=True)
                factory.write_text(f"passwd: files\ngroup: files\nshadow: files\nhosts: {hosts}\n")
                commands = (
                    _install_commands()
                    .replace("%{datadir}", str(root / "share"))
                    .replace("%{install-root}", str(root / "image"))
                    .replace("%{sysconfdir}", "/etc")
                )
                result = subprocess.run(
                    ["bash", "-eu", "-c", commands],
                    cwd=root,
                    env={"PATH": os.environ["PATH"]},
                    capture_output=True,
                    text=True,
                    check=False,
                )

                self.assertEqual(result.returncode, 1)
                self.assertIn("hosts lacks 'files myhostname mdns4_minimal", result.stderr)
                self.assertIn(f"hosts: {hosts}\n", result.stderr)

    def test_installs_from_systemd_factory_and_preserves_other_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            datadir = root / "staged/usr/share"
            sysconfdir = root / "glibc/etc"
            install_root = root / "image"
            factory = datadir / "factory/etc/nsswitch.conf"
            factory.parent.mkdir(parents=True)
            factory.write_text(
                "passwd: files systemd\n"
                "group: files systemd\n"
                "shadow: files\n"
                "hosts: mymachines resolve [!UNAVAIL=return] files myhostname dns\n"
                "netgroup: nis\n"
            )

            commands = (
                _install_commands()
                .replace("%{datadir}", str(datadir))
                .replace("%{install-root}", str(install_root))
                .replace("%{sysconfdir}", str(sysconfdir))
            )
            result = subprocess.run(
                ["bash", "-eu", "-c", commands],
                cwd=root,
                env={"PATH": os.environ["PATH"]},
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            installed = (
                install_root / str(sysconfdir).lstrip("/") / "nsswitch.conf"
            ).read_text()
            self.assertIn("passwd: files sss systemd\n", installed)
            self.assertIn("group: files sss systemd\n", installed)
            self.assertIn("shadow: files sss\n", installed)
            # systemd-resolved's mDNS is off (network.bst), so nss-mdns must
            # answer .local names before `resolve` ends the lookup. It ends the
            # lookup itself for a .local name avahi does not know, so
            # /etc/hosts and the machine's own name come before it.
            self.assertIn(
                "hosts: mymachines files myhostname mdns4_minimal [NOTFOUND=return] "
                "resolve [!UNAVAIL=return] dns\n",
                installed,
            )
            self.assertIn("netgroup: nis\n", installed)
            # The copy tmpfiles.d restores from is the same file (#594).
            restored = install_root / str(factory).lstrip("/")
            self.assertEqual(restored.read_text(), installed)


if __name__ == "__main__":
    unittest.main()
