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
PROOF = ROOT / "scripts/system-proof.sh"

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
SERVICES = [f"virt{daemon}d.service" for daemon in (*DRIVERS, "log", "lock")]
# Units the recipe never enables, but which a hand-made setup may have enabled:
# the monolithic daemon and the proxy, including their remote sockets.
LIBVIRTD = ["libvirtd.service"] + [
    f"libvirtd{suffix}.socket" for suffix in ("", "-ro", "-admin", "-tcp", "-tls")
]
PROXY = ["virtproxyd.service"] + [
    f"virtproxyd{suffix}.socket" for suffix in ("", "-ro", "-admin", "-tcp", "-tls")
]
EVERY_UNIT = SOCKETS + SERVICES + LIBVIRTD + PROXY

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
    ) -> tuple[int, list[list[str]], str]:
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
                    # The recipe's own output is far below the pty buffer size,
                    # so it can be read after the recipe exits.
                    result = subprocess.run(
                        command, env=env, stdin=slave, stdout=slave, stderr=slave,
                        timeout=30, check=False,
                    )
                    os.set_blocking(master, False)
                    output = os.read(master, 65536).decode()
                finally:
                    os.close(slave)
                    os.close(master)
            else:
                result = subprocess.run(
                    command, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                    timeout=30, check=False,
                )
                output = result.stderr.decode()
            log = calls.read_text().splitlines() if calls.exists() else []
        return result.returncode, [line.split() for line in log], output

    def assert_call(self, call: list[str], prefix: list[str], units: list[str]) -> None:
        self.assertEqual(call[: len(prefix)], prefix)
        self.assertCountEqual(call[len(prefix) :], units)

    def test_enables_and_starts_the_local_sockets(self) -> None:
        code, calls, output = self.run_recipe(enabled=[])
        self.assertEqual(code, 0)
        self.assertIn("System virtualisation is disabled.", output)
        self.assertEqual(len(calls), 1, calls)
        self.assert_call(calls[0], ["sudo", "systemctl", "enable", "--now"], SOCKETS)

    def test_partly_enabled_setup_is_reported_and_completed(self) -> None:
        # A lone service or remote socket counts: it can start libvirt at boot.
        for unit in (
            "virtqemud.socket",
            "virtqemud.service",
            "virtlogd.service",
            "virtproxyd-tcp.socket",
        ):
            with self.subTest(unit=unit):
                code, calls, output = self.run_recipe(enabled=[unit])
                self.assertEqual(code, 0)
                self.assertIn("System virtualisation is only partly enabled.", output)
                self.assertNotIn("is disabled", output)
                self.assertEqual(len(calls), 1, calls)
                self.assert_call(
                    calls[0], ["sudo", "systemctl", "enable", "--now"], SOCKETS
                )

    def test_monolithic_libvirtd_is_replaced_not_run_alongside(self) -> None:
        for unit in ("libvirtd.service", "libvirtd.socket", "libvirtd-tls.socket"):
            with self.subTest(unit=unit):
                code, calls, output = self.run_recipe(enabled=[unit])
                self.assertEqual(code, 0)
                self.assertIn("libvirtd is enabled", output)
                self.assertEqual(len(calls), 2, calls)
                self.assert_call(
                    calls[0], ["sudo", "systemctl", "disable", "--now"], LIBVIRTD
                )
                self.assert_call(
                    calls[1], ["sudo", "systemctl", "enable", "--now"], SOCKETS
                )

    def test_second_run_disables_sockets_and_services(self) -> None:
        # Disabling a socket leaves an enabled service to start it again at
        # boot, so everything that can do so is disabled, not only stopped.
        code, calls, output = self.run_recipe(enabled=SOCKETS)
        self.assertEqual(code, 0)
        self.assertIn("System virtualisation is enabled.", output)
        self.assertEqual(len(calls), 1, calls)
        self.assert_call(
            calls[0], ["sudo", "systemctl", "disable", "--now"], EVERY_UNIT
        )

    def test_declining_changes_nothing(self) -> None:
        for enabled in ([], ["virtqemud.socket"], ["libvirtd.socket"], SOCKETS):
            with self.subTest(enabled=enabled[:1]):
                code, calls, _ = self.run_recipe(enabled=enabled, confirm=False)
                self.assertEqual(code, 0)
                self.assertEqual(calls, [])

    def test_without_a_terminal_fails_and_changes_nothing(self) -> None:
        for enabled in ([], SOCKETS):
            with self.subTest(enabled=bool(enabled)):
                code, calls, _ = self.run_recipe(enabled=enabled, terminal=False)
                self.assertNotEqual(code, 0)
                self.assertEqual(calls, [])

# A guest that remembers unit states, for the section of system-proof.sh.
GUEST_STUBS = {
    "sudo": '[ "$1" != -n ] || shift\nexec "$@"\n',
    "systemctl": r"""
verb=$1; shift
case "$verb" in
    is-enabled) [ "$1" != --quiet ] || { [ -e "$STATE/enabled.$2" ]; exit; }
        if [ -e "$STATE/enabled.$1" ]; then echo enabled; else echo disabled; exit 1; fi ;;
    is-active) if [ -e "$STATE/active.$1" ]; then echo active; else echo inactive; exit 3; fi ;;
    enable|disable)
        [ "$1" != --now ] || shift
        for unit; do
            [ "$unit" != "${BROKEN_UNIT:-}" ] || { echo "Failed to $verb unit $unit" >&2; exit 1; }
            if [ "$verb" = enable ]; then touch "$STATE/enabled.$unit" "$STATE/active.$unit"
            else rm -f "$STATE/enabled.$unit" "$STATE/active.$unit"; fi
        done ;;
esac
""",
    # A real confirm: it reads the answer from the recipe's terminal.
    "gum": '[ "$1" = confirm ] || exit 0\necho "$2"\nread -rsn1 key\n[ "$key" = y ]\n',
    "virsh": 'echo "virsh $*" >> "$STATE/virsh"\n[ "$3" != "${VIRSH_FAILS:-}" ]\n',
    "ujust": '[ -z "${OLD_PAYLOAD:-}" ] || { echo changelog; exit 0; }\n'
    'exec just --justfile "$SYSTEM_JUST" "$@"\n',
}


class SystemProofTests(unittest.TestCase):
    """The system virtualisation section of system-proof.sh, run against stubs."""

    def prove(self, enabled: tuple[str, ...] = (), **env: str) -> tuple[str, set[str], str]:
        text = PROOF.read_text()
        start = text.index('echo "System virtualisation')
        section = text[start:text.index("# Bugs found on real hardware", start)]
        with tempfile.TemporaryDirectory() as tmp:
            bindir, state, copies = (Path(tmp, n) for n in ("bin", "state", "var-tmp"))
            for path in (bindir, state, copies):
                path.mkdir()
            for name, body in GUEST_STUBS.items():
                (bindir / name).write_text("#!/bin/bash\n" + body)
                (bindir / name).chmod(0o755)
            (copies / "system.just").write_text(SYSTEM_JUST.read_text())
            for unit in enabled:
                (state / f"enabled.{unit}").touch()
            script = (
                "set -uo pipefail\nfails=0\n"
                'ok() { echo "  ok: $*"; }\n'
                'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
                + section.replace("/var/tmp", str(copies))
                + 'echo "fails=$fails"\n'
            )
            result = subprocess.run(
                ["bash", "-s"], input=script, capture_output=True, text=True, timeout=150,
                env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                         STATE=str(state), SYSTEM_JUST=str(SYSTEM_JUST), **env),
            )
            left = {p.name for p in state.iterdir() if p.name != "virsh"}
            virsh = (state / "virsh").read_text() if (state / "virsh").exists() else ""
        return result.stdout + result.stderr, left, virsh

    def test_enables_checks_libvirt_and_disables_again(self) -> None:
        out, left, virsh = self.prove()
        self.assertIn("fails=0", out)
        self.assertIn("with the image's ujust", out)
        self.assertIn(f"ok: all {len(SOCKETS)} sockets are enabled and active", out)
        self.assertIn(f"ok: all {len(SOCKETS)} sockets are disabled and inactive", out)
        self.assertIn("virsh -c qemu:///system list\n", virsh)
        self.assertIn("virsh -c qemu:///system net-list --all\n", virsh)
        self.assertEqual(left, set())

    def test_older_payload_runs_the_checkouts_recipe(self) -> None:
        out, left, _ = self.prove(OLD_PAYLOAD="1")
        self.assertIn("fails=0", out)
        self.assertIn("this checkout's system.just", out)
        self.assertEqual(left, set())

    def test_libvirt_not_answering_fails_and_still_disables(self) -> None:
        for command in ("list", "net-list"):
            with self.subTest(command):
                out, left, _ = self.prove(VIRSH_FAILS=command)
                self.assertIn(f"FAIL: virsh -c qemu:///system {command}", out)
                self.assertNotIn("KNOWN", out)
                self.assertEqual(left, set())

    def test_partial_enable_fails_and_is_cleaned_up(self) -> None:
        out, left, _ = self.prove(BROKEN_UNIT="virtstoraged.socket")
        self.assertIn("FAIL: toggle-virtualisation exited", out)
        self.assertIn("FAIL: not enabled and active:", out)
        self.assertEqual(left, set())

    def test_an_already_enabled_guest_is_not_touched(self) -> None:
        out, left, virsh = self.prove(enabled=("virtqemud.socket",))
        self.assertIn("FAIL: enabled or active before the recipe ran: virtqemud.socket", out)
        self.assertEqual(left, {"enabled.virtqemud.socket"})
        self.assertEqual(virsh, "")


if __name__ == "__main__":
    unittest.main()
