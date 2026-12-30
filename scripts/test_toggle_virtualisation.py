#!/usr/bin/env python3
"""Behaviour of `ujust toggle-virtualisation`, with sudo, systemctl and gum stubbed."""

import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SYSTEM_JUST = ROOT / "files/just-overrides/system.just"

DRIVERS = ("qemu", "interface", "network", "nodedev", "nwfilter", "secret", "storage")
SOCKETS = [
    f"virt{driver}d{suffix}.socket"
    for driver in DRIVERS
    for suffix in ("", "-ro", "-admin")
] + [
    f"virt{daemon}d{suffix}.socket"
    for daemon in ("log", "lock")
    for suffix in ("", "-admin")
]
SERVICES = [f"virt{driver}d.service" for driver in DRIVERS]

STUBS = {
    "sudo": '#!/bin/sh\necho "sudo $*" >> "$CALLS"\n',
    # is-enabled succeeds for the units listed in $ENABLED; anything else that
    # reaches systemctl without sudo is logged so the tests can reject it.
    "systemctl": (
        "#!/bin/sh\n"
        'if [ "$1" = is-enabled ]; then\n'
        '    for unit; do :; done\n'
        '    case " $ENABLED " in *" $unit "*) exit 0 ;; esac\n'
        "    exit 1\n"
        "fi\n"
        'echo "systemctl $*" >> "$CALLS"\n'
    ),
    "gum": '#!/bin/sh\n[ "$1" != confirm ] || exit "$CONFIRM"\n',
}


class ToggleVirtualisationTests(unittest.TestCase):
    def run_recipe(
        self, enabled: list[str], confirm: bool = True, terminal: bool = True
    ) -> tuple[int, list[list[str]]]:
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in STUBS.items():
                stub = Path(tmp, name)
                stub.write_text(body)
                stub.chmod(0o755)
            calls = Path(tmp, "calls")
            env = dict(
                os.environ,
                PATH=f"{tmp}:{os.environ['PATH']}",
                CALLS=str(calls),
                ENABLED=" ".join(enabled),
                CONFIRM="0" if confirm else "1",
            )
            command = ["just", "--justfile", str(SYSTEM_JUST), "toggle-virtualisation"]
            if terminal:
                master, slave = pty.openpty()
                try:
                    # The recipe's own output is far below the pty buffer size.
                    result = subprocess.run(
                        command, env=env, stdin=slave, stdout=slave, stderr=slave,
                        timeout=30, check=False,
                    )
                finally:
                    os.close(slave)
                    os.close(master)
            else:
                result = subprocess.run(
                    command, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                    timeout=30, check=False,
                )
            log = calls.read_text().splitlines() if calls.exists() else []
        return result.returncode, [line.split() for line in log]

    def assert_call(self, call: list[str], prefix: list[str], units: list[str]) -> None:
        self.assertEqual(call[: len(prefix)], prefix)
        self.assertCountEqual(call[len(prefix) :], units)

    def test_enables_and_starts_the_local_sockets(self) -> None:
        code, calls = self.run_recipe(enabled=[])
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1, calls)
        self.assert_call(calls[0], ["sudo", "systemctl", "enable", "--now"], SOCKETS)

    def test_partly_enabled_setup_is_completed(self) -> None:
        code, calls = self.run_recipe(enabled=["virtqemud.socket"])
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1, calls)
        self.assert_call(calls[0], ["sudo", "systemctl", "enable", "--now"], SOCKETS)

    def test_second_run_disables_and_stops(self) -> None:
        code, calls = self.run_recipe(enabled=SOCKETS)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 2, calls)
        self.assert_call(calls[0], ["sudo", "systemctl", "disable", "--now"], SOCKETS)
        # virtlogd holds the consoles of running guests, so it is not killed.
        self.assert_call(calls[1], ["sudo", "systemctl", "stop"], SERVICES)

    def test_declining_changes_nothing(self) -> None:
        for enabled in ([], SOCKETS):
            with self.subTest(enabled=bool(enabled)):
                code, calls = self.run_recipe(enabled=enabled, confirm=False)
                self.assertEqual(code, 0)
                self.assertEqual(calls, [])

    def test_without_a_terminal_fails_and_changes_nothing(self) -> None:
        for enabled in ([], SOCKETS):
            with self.subTest(enabled=bool(enabled)):
                code, calls = self.run_recipe(enabled=enabled, terminal=False)
                self.assertNotEqual(code, 0)
                self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
