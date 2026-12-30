#!/usr/bin/env python3
"""Keep SSSD's systemd support in bluefin/sssd.bst."""

from pathlib import Path
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/sssd.bst"


def _dependencies(key: str) -> list[str]:
    match = re.search(rf"(?m)^{key}:\n((?:^- .*\n|^ *#.*\n)+)", ELEMENT.read_text())
    if match is None:
        raise AssertionError(f"element has no {key} block")
    return re.findall(r"(?m)^- (\S+)", match.group(1))


def _configure_commands() -> str:
    match = re.search(
        r"(?m)^  configure-commands:\n  - \|\n((?:^    .*\n|^ *\n)+)",
        ELEMENT.read_text(),
    )
    if match is None:
        raise AssertionError("element has no configure-commands block")
    return textwrap.dedent(match.group(1))


class SssdBuildTests(unittest.TestCase):
    def _configure(self, config_h: str) -> subprocess.CompletedProcess[str]:
        """Run the element's commands with a configure that writes config_h."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config.h.fixture").write_text(config_h)
            commands = (
                _configure_commands()
                .replace("%{configure}", "cp config.h.fixture config.h")
                .replace("%{bindir}", "/usr/bin")
            )
            return subprocess.run(
                ["sh", "-e", "-c", commands],
                cwd=root,
                env={"PATH": os.environ["PATH"]},
                capture_output=True,
                text=True,
                check=False,
            )

    def test_configure_can_read_systemd_pc(self) -> None:
        self.assertIn("freedesktop-sdk.bst:components/systemd.bst", _dependencies("build-depends"))
        self.assertIn("freedesktop-sdk.bst:components/systemd-libs.bst", _dependencies("depends"))
        self.assertIn(
            "    --with-systemdconfdir=%{sysconfdir}/systemd/system\n", ELEMENT.read_text()
        )

    def test_configure_with_systemd_support_passes(self) -> None:
        result = self._configure(
            '#define HAVE_SYSTEMD 1\n#define NSUPDATE_PATH "/stub/nsupdate"\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_configure_without_systemd_support_fails_the_build(self) -> None:
        result = self._configure(
            '/* #undef HAVE_SYSTEMD */\n#define NSUPDATE_PATH "/stub/nsupdate"\n'
        )
        self.assertNotEqual(result.returncode, 0)

    def test_unconfigured_sssd_skips_its_responder_sockets(self) -> None:
        text = ELEMENT.read_text()
        block = text.split("    # sssd.service is skipped", 1)[1].split("    - |\n", 1)[1]
        block = textwrap.dedent(block.split('> "$dropin/50-ohio-configured.conf"', 1)[0]
                                + '> "$dropin/50-ohio-configured.conf"\n      done\n')
        with tempfile.TemporaryDirectory() as tmp:
            script = block.replace("%{install-root}", tmp).replace("%{indep-libdir}", "/usr/lib")
            subprocess.run(["bash", "-eu", "-c", script], check=True)
            for unit in ("nss", "pam", "pam-priv", "ssh"):
                dropin = Path(tmp) / f"usr/lib/systemd/system/sssd-{unit}.socket.d/50-ohio-configured.conf"
                self.assertEqual(
                    dropin.read_text(),
                    "[Unit]\nConditionPathExists=|/etc/sssd/sssd.conf\n"
                    "ConditionDirectoryNotEmpty=|/etc/sssd/conf.d/\n",
                )


if __name__ == "__main__":
    unittest.main()
