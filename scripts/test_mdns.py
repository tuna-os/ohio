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
WORKFLOW = ROOT / ".github/workflows/test-plain-install.yml"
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


def guest_options() -> str:
    """The shell options the guest script sets for itself; the `set -e` at the
    top of system-proof.sh is the host's and does not reach the guest."""
    match = re.search(r"<<'GUEST'.*\n(set .*)\n", PROOF.read_text())
    if match is None:
        raise AssertionError("the guest script does not start with its shell options")
    return match.group(1)


def run_proof(**kwargs) -> str:
    """Run the section with the guest's own options, and with errexit on top: a
    failed lookup must be retried and reported, not end the script."""
    out = run_section(guest_options(), **kwargs)
    errexit = run_section(guest_options() + "\nset -e", **kwargs)
    if errexit != out:
        raise AssertionError(f"errexit changes the proof:\n{out}\n--- with errexit:\n{errexit}")
    return out


def run_section(
    options: str, *, dropin: bool = True, optional: bool = False, lookup_failures: int = 0, **fakes: str
) -> str:
    """Run the proof's mDNS section against stubbed commands; return its output.
    Each kind of lookup fails lookup_failures times before it answers."""
    values = {
        "ACTIVE": "active",
        "JOURNAL": "avahi-daemon 0.8 starting up.",
        "RESOLVECTL": "Global: no\nLink 2 (enp0s2): no",
        "FQDN": 's "ohio-2.local"',
        "MODULE_ADDR": "10.0.2.15       STREAM ohio-2.local",
        "HOSTS_ADDR": "10.0.2.15       STREAM ohio-2.local",
    } | fakes
    # Appends to a file per lookup, and fails until it has enough lines.
    flaky = (
        'calls="$CALLS/${0##*/}-$1"\necho >> "$calls"\n'
        '[ "$(wc -l < "$calls")" -gt "$LOOKUP_FAILURES" ] || exit 1\n'
    )
    stubs = {
        "systemctl": 'echo "$ACTIVE"\n[ "$ACTIVE" = active ]\n',
        "resolvectl": '[ "$*" = mdns ] && printf "%s\\n" "$RESOLVECTL"\n',
        "busctl": flaky + '[ -n "$FQDN" ] && printf "%s\\n" "$FQDN"\n',
        # Answers only for the name avahi gave, as nss-mdns would.
        "getent": flaky + 'case "$*" in\n'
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
        calls = Path(tmp) / "calls"
        calls.mkdir()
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
        script = (
            f"{options}\n"
            'fails=0\nok() { echo "  ok: $*"; }\n'
            'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
            'journal() { [ "$*" = "-u avahi-daemon.service" ] && printf "%s\\n" "$JOURNAL"; }\n'
            + section.replace(DROPIN, str(fake_dropin))
            + 'echo "fails=$fails"\n'
        )
        env = {
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "OHIO_SYSTEM_PROOF": "optional" if optional else "required",
            "CALLS": str(calls),
            "LOOKUP_FAILURES": str(lookup_failures),
        } | values
        return subprocess.run(
            ["bash", "-c", script], env=env, check=False,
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
        self.assertEqual(out.count("  ok: "), 5, out)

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

    def test_no_name_from_avahi_fails(self) -> None:
        self.assert_one_failure(run_proof(FQDN=""), "avahi gave no host name")

    def test_failed_lookups_are_retried(self) -> None:
        out = run_proof(lookup_failures=2)
        self.assertIn("fails=0\n", out)
        self.assertIn("  ok: nss-mdns resolves ohio-2.local to 10.0.2.15\n", out)
        self.assertIn("  ok: the hosts line resolves ohio-2.local to 10.0.2.15\n", out)

    def test_missing_dropin(self) -> None:
        out = run_proof(dropin=False, optional=True)
        self.assertIn("  skipped: the installed payload predates ohio-mdns.conf\n", out)
        self.assertIn("fails=0\n", out)
        self.assertNotIn("  ok: ", out)
        self.assert_one_failure(run_proof(dropin=False), "resolved.conf.d/ohio-mdns.conf is not installed")

    def test_desktop_failure_does_not_hide_the_proof(self) -> None:
        steps = re.split(r"(?m)^      - ", WORKFLOW.read_text())
        proof = [step for step in steps if "\n        id: system_proof\n" in step]
        self.assertEqual(len(proof), 1)
        self.assertIn(
            "\n        if: ${{ !cancelled() && steps.plain_test.outcome != 'skipped' }}\n",
            proof[0],
        )
        # The job still goes red when the desktop proof fails.
        self.assertTrue(any(step.startswith("name: Fail if plain test failed\n") for step in steps))


if __name__ == "__main__":
    unittest.main()
