#!/usr/bin/env python3
"""Check that avahi is the image's only mDNS stack (bluefin/network.bst), and
the mDNS section of system-proof.sh that measures it on a booted system."""
from __future__ import annotations

import configparser
import os
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/network.bst"
PROOF = ROOT / "scripts/system-proof.sh"
DROPIN = "/usr/lib/systemd/resolved.conf.d/ohio-mdns.conf"
AVAHI_WARNING = (
    "*** WARNING: Detected another IPv4 mDNS stack running on this host. "
    "This makes mDNS unreliable and is thus not recommended. ***"
)


def install_commands() -> str:
    text = ELEMENT.read_text()
    _, _, block = text.partition("  install-commands:\n")
    commands = re.findall(r"(?m)^  - \|\n((?:^    .*\n|^ *\n)+)", block)
    if not commands:
        raise AssertionError("element has no install-commands block")
    return "\n".join(textwrap.dedent(command) for command in commands)


class MdnsTests(unittest.TestCase):
    def test_resolved_leaves_mdns_to_avahi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            commands = (
                install_commands()
                .replace("%{install-root}", tmp)
                .replace("%{indep-libdir}", "/usr/lib")
                .replace("%{sysconfdir}", "/etc")
            )
            subprocess.run(
                ["bash", "-eu", "-c", commands],
                env={"PATH": os.environ["PATH"]},
                check=True,
            )
            dropin = Path(tmp) / "usr/lib/systemd/resolved.conf.d/ohio-mdns.conf"
            self.assertTrue(dropin.is_file(), "ohio-mdns.conf is not installed")
            self.assertEqual(dropin.stat().st_mode & 0o777, 0o644)
            config = configparser.ConfigParser()
            config.read_string(dropin.read_text())
            self.assertEqual(config["Resolve"]["MulticastDNS"], "no")


def proof_section() -> str:
    text = PROOF.read_text()
    start = text.index('echo "mDNS"')
    return text[start:text.index('echo "Enterprise login clients (#116)"', start)]


OHIO_HOSTS = (
    "hosts: mymachines files myhostname mdns4_minimal [NOTFOUND=return] "
    "resolve [!UNAVAIL=return] dns"
)


def run_proof(
    *, dropin: bool = True, optional: bool = False, nsswitch: str = OHIO_HOSTS, **fakes: str
) -> str:
    """Run the proof's mDNS section against stubbed commands; return its output."""
    values = {
        "ACTIVE": "active",
        "JOURNAL": "avahi-daemon 0.8 starting up.",
        "RESOLVECTL": "Global: no\nLink 2 (enp0s2): no",
        "FQDN": 's "ohio-2.local"',
        "MODULE_ADDR": "10.0.2.15       STREAM ohio-2.local",
        "HOSTS_ADDR": "10.0.2.15       STREAM ohio-2.local",
    } | fakes
    stubs = {
        "systemctl": 'echo "$ACTIVE"\n[ "$ACTIVE" = active ]\n',
        "resolvectl": '[ "$*" = mdns ] && printf "%s\\n" "$RESOLVECTL"\n',
        "busctl": '[ -n "$FQDN" ] && printf "%s\\n" "$FQDN"\n',
        # Answers only for the name avahi gave, as nss-mdns would.
        "getent": 'case "$*" in\n'
        '"-s hosts:mdns4_minimal ahostsv4 ohio-2.local") out=$MODULE_ADDR;;\n'
        '"ahostsv4 ohio-2.local") out=$HOSTS_ADDR;;\n'
        "*) exit 1;;\n"
        "esac\n"
        '[ -n "$out" ] || exit 2\nprintf "%s\\n" "$out"\n',
        "sleep": "exit 0\n",
    }
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        for name, body in stubs.items():
            path = bindir / name
            path.write_text("#!/bin/bash\n" + body)
            path.chmod(0o755)
        fake_dropin = Path(tmp) / "ohio-mdns.conf"
        if dropin:
            fake_dropin.touch()
        section = proof_section()
        if DROPIN not in section:
            raise AssertionError(f"the mDNS section does not check {DROPIN}")
        fake_nsswitch = Path(tmp) / "nsswitch.conf"
        fake_nsswitch.write_text(nsswitch + "\n")
        script = (
            "set -uo pipefail\n"
            'fails=0\nok() { echo "  ok: $*"; }\n'
            'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
            # As journalctl: without -q, no matching entry prints a notice.
            'journal() {\n'
            '  local quiet=""; [ "$1" != -q ] || { quiet=1; shift; }\n'
            '  [ "$*" = "-u avahi-daemon.service" ] || return 1\n'
            '  if [ -n "$JOURNAL" ]; then printf "%s\\n" "$JOURNAL"\n'
            '  elif [ -z "$quiet" ]; then echo "-- No entries --"; fi\n'
            '}\n'
            + section.replace(DROPIN, str(fake_dropin)).replace("/etc/nsswitch.conf", str(fake_nsswitch))
            + 'echo "fails=$fails"\n'
        )
        env = {
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "OHIO_SYSTEM_PROOF": "optional" if optional else "required",
        } | values
        return subprocess.run(
            ["bash", "-c", script], env=env, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60,
        ).stdout


class MdnsProofTests(unittest.TestCase):
    """The mDNS section of system-proof.sh."""

    def assert_one_failure(self, out: str, message: str) -> None:
        self.assertIn(f"FAIL: {message}", out)
        self.assertIn("fails=1\n", out)

    def test_all_good(self) -> None:
        out = run_proof()
        self.assertIn("fails=0\n", out)
        self.assertNotIn("skipped", out)
        self.assertEqual(out.count("  ok: "), 6, out)

    def test_inactive_avahi_fails(self) -> None:
        self.assert_one_failure(run_proof(ACTIVE="inactive"), "avahi-daemon.service is inactive")

    def test_avahi_warning_fails(self) -> None:
        for family in ("IPv4", "IPv6"):
            with self.subTest(family):
                warning = AVAHI_WARNING.replace("IPv4", family)
                out = run_proof(JOURNAL=f"avahi-daemon 0.8 starting up.\n{warning}")
                self.assert_one_failure(out, "avahi detected another mDNS stack")
                self.assertIn(f"    | {warning}\n", out)

    def test_empty_avahi_journal_fails(self) -> None:
        self.assert_one_failure(run_proof(JOURNAL=""), "no avahi-daemon.service journal")

    def test_resolved_mdns_fails(self) -> None:
        for output in (
            "Global: yes\nLink 2 (enp0s2): no",
            "Global: no\nLink 2 (enp0s2): yes",
            "",
        ):
            with self.subTest(output):
                out = run_proof(RESOLVECTL=output)
                self.assert_one_failure(out, "systemd-resolved")
                for line in output.splitlines():
                    self.assertIn(f"    | {line}\n", out)

    def test_unresolved_local_name_fails(self) -> None:
        self.assert_one_failure(run_proof(MODULE_ADDR=""), "nss-mdns does not resolve ohio-2.local")
        self.assert_one_failure(run_proof(HOSTS_ADDR=""), "the hosts line does not resolve ohio-2.local")

    def test_hosts_line_without_mdns_before_resolve_fails(self) -> None:
        # A machine's own .local name resolves through myhostname or resolved
        # even with systemd's stock file, so the line itself is checked (#594).
        for hosts in (
            "hosts: mymachines resolve [!UNAVAIL=return] files myhostname dns",
            "hosts: files resolve [!UNAVAIL=return] mdns4_minimal [NOTFOUND=return] dns",
            "hosts: files resolve # mdns4_minimal resolve",
        ):
            with self.subTest(hosts):
                out = run_proof(nsswitch=hosts)
                self.assert_one_failure(out, "the hosts line lacks mdns4_minimal before resolve")

    def test_no_name_from_avahi_fails(self) -> None:
        self.assert_one_failure(run_proof(FQDN=""), "avahi gave no host name")

    def test_missing_dropin(self) -> None:
        out = run_proof(dropin=False, optional=True)
        self.assertIn("  skipped: the installed payload predates ohio-mdns.conf\n", out)
        self.assertIn("fails=0\n", out)
        self.assertNotIn("  ok: ", out)
        self.assert_one_failure(run_proof(dropin=False), "resolved.conf.d/ohio-mdns.conf is not installed")


if __name__ == "__main__":
    unittest.main()
