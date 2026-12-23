#!/usr/bin/env python3
"""Offline tests for tuna/bluefin-cli-migrate.bst and ohio-bluefin-cli-migrate."""
from __future__ import annotations

import configparser
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/bluefin-cli-migrate/ohio-bluefin-cli-migrate"
SERVICE = ROOT / "files/tuna/bluefin-cli-migrate/ohio-bluefin-cli-migrate.service"
PROOF = ROOT / "scripts/system-proof.sh"
DESKTOP_PROOF = ROOT / "scripts/desktop-fastfetch-proof.sh"
PLAIN_WORKFLOW = ROOT / ".github/workflows/test-plain-install.yml"
ELEMENT = ROOT / "elements/tuna/bluefin-cli-migrate.bst"

OLD_TAP = "ublue-os/experimental-tap"
NEW_TAP = "tuna-os/tap"
FORMULA = f"{NEW_TAP}/bluefin-cli"
MANUAL_COMMANDS = (
    "brew tap tuna-os/tap",
    "brew uninstall --ignore-dependencies bluefin-cli",
    "brew install tuna-os/tap/bluefin-cli",
)
MIGRATION = [
    ["tap", NEW_TAP],
    ["trust", "--formula", FORMULA],
    ["fetch", "--formula", FORMULA],
    ["uninstall", "--ignore-dependencies", "bluefin-cli"],
    ["install", "--formula", FORMULA],
]

# Logs each call and mirrors what uninstall and install do to the keg.
FAKE_BREW = """#!{python}
import json
from pathlib import Path
import shutil
import sys

prefix = Path({prefix!r})
argv = sys.argv[1:]
with (prefix / "calls").open("a") as log:
    log.write(json.dumps(argv) + "\\n")
if argv[0] in {fail!r}:
    sys.exit(1)
keg = prefix / "opt/bluefin-cli"
if argv[0] == "uninstall":
    shutil.rmtree(keg)
if argv[0] == "install":
    keg.mkdir(parents=True)
    (keg / "INSTALL_RECEIPT.json").write_text('{{"source": {{"tap": "tuna-os/tap"}}}}')
"""


class BluefinCliMigrateTests(unittest.TestCase):
    """Tests for packaging wiring and the per-user bluefin-cli migration."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.home.mkdir()
        self.prefix = Path(tmp.name) / "linuxbrew"
        (self.prefix / "Cellar").mkdir(parents=True)

    def install_brew(self, *fail: str) -> None:
        brew = self.prefix / "bin/brew"
        brew.parent.mkdir(exist_ok=True)
        brew.write_text(
            FAKE_BREW.format(python=sys.executable, prefix=str(self.prefix), fail=fail)
        )
        brew.chmod(0o755)

    def install_cli(self, receipt: str) -> None:
        keg = self.prefix / "opt/bluefin-cli"
        keg.mkdir(parents=True)
        (keg / "INSTALL_RECEIPT.json").write_text(receipt)

    def install_cli_from(self, tap: str) -> None:
        self.install_cli(json.dumps({"source": {"tap": tap}}))

    def tap(self) -> str:
        receipt = self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json"
        return json.loads(receipt.read_text())["source"]["tap"]

    def migrate(self) -> tuple[list[list[str]], str]:
        """Run the hook once; return the brew calls it made and its output."""
        log = self.prefix / "calls"
        log.unlink(missing_ok=True)
        env = {k: v for k, v in os.environ.items() if k != "XDG_STATE_HOME"}
        res = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--prefix", str(self.prefix)],
            env={**env, "HOME": str(self.home)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        calls = log.read_text().splitlines() if log.exists() else []
        return [json.loads(call) for call in calls], res.stdout + res.stderr

    def assert_manual_commands(self, output: str) -> None:
        for command in MANUAL_COMMANDS:
            self.assertIn(command, output)

    def test_element_service_and_justfile_wiring(self) -> None:
        self.assertTrue(SCRIPT.stat().st_mode & stat.S_IXUSR)
        element = ELEMENT.read_text(encoding="utf-8")
        for expected in (
            "path: files/tuna/bluefin-cli-migrate",
            "freedesktop-sdk.bst:components/python3.bst",
            '%{prefix}/libexec/ohio-bluefin-cli-migrate"',
            '%{indep-libdir}/systemd/user/ohio-bluefin-cli-migrate.service"',
            '%{indep-libdir}/systemd/user/default.target.wants/ohio-bluefin-cli-migrate.service"',
        ):
            self.assertIn(expected, element)
        deps = (ROOT / "elements/bluefin/deps.bst").read_text(encoding="utf-8")
        self.assertIn("  - tuna/bluefin-cli-migrate.bst\n", deps)
        justfile = (ROOT / "Justfile").read_text(encoding="utf-8")
        self.assertIn("scripts.test_bluefin_cli_migrate", justfile)

        service = configparser.RawConfigParser(strict=False)
        service.optionxform = str
        service.read(SERVICE, encoding="utf-8")
        self.assertEqual(
            service["Service"]["ExecStart"],
            "/usr/libexec/ohio-bluefin-cli-migrate --wait-online",
        )
        # A oneshot would hold default.target for the whole download.
        self.assertEqual(service["Service"]["Type"], "exec")
        self.assertEqual(service["Install"]["WantedBy"], "default.target")

    def test_readme_lists_the_manual_commands(self) -> None:
        self.assert_manual_commands((ROOT / "README.md").read_text(encoding="utf-8"))

    def test_moves_experimental_tap_install_once(self) -> None:
        self.install_brew()
        self.install_cli_from(OLD_TAP)
        calls, _ = self.migrate()
        self.assertEqual(calls, MIGRATION)
        self.assertEqual(self.tap(), NEW_TAP)
        self.assertEqual(self.migrate(), ([], ""))

    def test_leaves_other_states_alone(self) -> None:
        self.install_brew()
        self.assertEqual(self.migrate(), ([], ""), "bluefin-cli not installed")
        for receipt in (
            '{"source": {"tap": "tuna-os/tap"}}',
            '{"source": {"tap": "someone/else"}}',
            '{"source": {"tap": null}}',
            '{"source": null}',
            "[]",
            "not json",
        ):
            with self.subTest(receipt=receipt):
                self.install_cli(receipt)
                self.assertEqual(self.migrate(), ([], ""))
                (self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json").unlink()
                (self.prefix / "opt/bluefin-cli").rmdir()

    def test_without_brew(self) -> None:
        self.assertEqual(self.migrate(), ([], ""), "nothing to migrate")
        self.install_cli_from(OLD_TAP)
        calls, output = self.migrate()
        self.assertEqual(calls, [])
        self.assert_manual_commands(output)

    def test_brew_without_trust_command_still_migrates(self) -> None:
        self.install_brew("trust")
        self.install_cli_from(OLD_TAP)
        self.assertEqual(self.migrate()[0], MIGRATION)
        self.assertEqual(self.tap(), NEW_TAP)

    def test_failure_before_uninstall_keeps_the_old_install(self) -> None:
        for step in ("tap", "fetch", "uninstall"):
            with self.subTest(step=step):
                self.install_brew(step)
                if step == "tap":
                    self.install_cli_from(OLD_TAP)
                calls, output = self.migrate()
                self.assertEqual(calls[-1][0], step)
                self.assert_manual_commands(output)
                self.assertEqual(self.tap(), OLD_TAP)

    def test_failed_install_is_retried_at_the_next_login(self) -> None:
        self.install_brew("install")
        self.install_cli_from(OLD_TAP)
        calls, output = self.migrate()
        self.assertEqual(calls, MIGRATION)
        self.assert_manual_commands(output)

        self.install_brew()
        calls, _ = self.migrate()
        self.assertEqual(calls, [c for c in MIGRATION if c[0] != "uninstall"])
        self.assertEqual(self.tap(), NEW_TAP)

        # Finished: a later deliberate uninstall is not undone.
        (self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json").unlink()
        (self.prefix / "opt/bluefin-cli").rmdir()
        self.assertEqual(self.migrate(), ([], ""))

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_skips_users_who_cannot_write_the_prefix(self) -> None:
        self.install_brew()
        self.install_cli_from(OLD_TAP)
        cellar = self.prefix / "Cellar"
        cellar.chmod(0o555)
        self.addCleanup(cellar.chmod, 0o755)
        self.assertEqual(self.migrate(), ([], ""))


# What the proof section calls in the guest. `restart` runs the real hook: the
# one named by a unit in the user's home once systemd has reloaded, else $HOOK.
PROOF_STUBS = {
    "systemctl": """case "$*" in
*ConditionTimestampMonotonic*) echo "$TRIED";;
*ConditionResult*) echo "$CONDITION";;
*ExecMainStatus*) echo "$MAIN_STATUS";;
*Result*) echo success;;
*is-active*) echo inactive; exit 3;;
*daemon-reload*)
    echo reload >>"$HOME/reloads"
    rm -f "$HOME/loaded"
    unit=$HOME/.config/systemd/user/ohio-bluefin-cli-migrate.service
    [ ! -e "$unit" ] || cp "$unit" "$HOME/loaded";;
*restart*)
    if [ -e "$HOME/loaded" ]; then
        HOOK=$(sed -n 's/^ExecStart=\\([^ ]*\\) --wait-online$/\\1/p' "$HOME/loaded")
        [ -x "$HOOK" ] || exit 1
        cp "$HOME/loaded" "$HOME/used"
    fi
    "$PYTHON" -B "$HOOK" --prefix "$PREFIX" 2>"$HOME/journal";;
esac
""",
    "busctl": 'printf \'{"type":"a(sbbsi)","data":[["%s",false,false,"%s",-1]]}\' $UNMET\n',
    "sudo": 'case "$*" in *--sync*) ;; *) cat "$HOME/journal";; esac\n',
    "sleep": 'exec /usr/bin/sleep 0.2\n',
    "uwelcome": "echo Welcome\n",
}
# Mirrors Homebrew's layout: a keg in the Cellar, linked from opt and bin.
PROOF_BREW = """#!/bin/bash
[ "$1" != "$FAIL_STEP" ] || exit 1
keg=$PREFIX/Cellar/bluefin-cli/1.0
case "$1" in
uninstall) rm -r "$PREFIX/Cellar/bluefin-cli" "$PREFIX/opt/bluefin-cli" "$PREFIX/bin/bluefin-cli";;
install)
    mkdir -p "$keg/bin"
    echo '{"source": {"tap": "tuna-os/tap"}}' >"$keg/INSTALL_RECEIPT.json"
    printf '#!/bin/bash\\n[ "$1" != init ] || echo "$INIT"\\n' >"$keg/bin/bluefin-cli"
    chmod +x "$keg/bin/bluefin-cli"
    ln -s "$keg" "$PREFIX/opt/bluefin-cli"
    ln -s "$keg/bin/bluefin-cli" "$PREFIX/bin/bluefin-cli";;
esac
"""


class SystemProofTests(unittest.TestCase):
    """The bluefin-cli section of system-proof.sh, run against stubs."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.prefix = Path(tmp.name) / "linuxbrew"
        self.bin = Path(tmp.name) / "bin"
        self.copies = Path(tmp.name) / "var-tmp"
        self.copies.mkdir()
        for path in (self.home, self.prefix / "Cellar", self.prefix / "bin", self.bin):
            path.mkdir(parents=True)
        for name, body in PROOF_STUBS.items():
            self.executable(self.bin / name, "#!/bin/bash\n" + body)
        self.executable(self.prefix / "bin/brew", PROOF_BREW)
        (self.home / ".bashrc").write_text("# mine\n")
        # As the image's profile.d and skel do. The mention is not a greeting.
        (self.home / ".profile").write_text(
            f'PATH={self.bin}:$PATH\n: uwelcome; : bluefin-cli motd show\n'
            '[ ! -t 1 ] || uwelcome\n. ~/.bashrc\n'
        )

    def executable(self, path: Path, text: str) -> None:
        path.write_text(text)
        path.chmod(0o755)

    def section(self) -> str:
        text = PROOF.read_text(encoding="utf-8")
        start = text.index('echo "bluefin-cli migration"')
        return text[start:text.index('echo "${fails} failure(s)"')]

    def prove(self, hook: Path = SCRIPT, **env: str) -> str:
        section = self.section().replace("/var/tmp", str(self.copies))
        for old, new in (
            ("/usr/libexec/ohio-bluefin-cli-migrate", str(hook)),
            ("/home/linuxbrew/.linuxbrew", str(self.prefix)),
        ):
            self.assertIn(old, section)
            section = section.replace(old, new)
        script = (
            "set -uo pipefail\nfails=0\n"
            'ok() { echo "  ok: $*"; }\n'
            'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
            'journal() { sudo -n journalctl -b --no-pager -o cat "$@"; }\n'
            + section
            + 'echo "fails=$fails"\n'
        )
        defaults = {
            "HOME": str(self.home),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "PYTHON": sys.executable,
            "HOOK": str(hook),
            "PREFIX": str(self.prefix),
            "TRIED": "123",
            "CONDITION": "yes",
            "MAIN_STATUS": "0",
            "UNMET": f"ConditionPathExists {self.prefix}/Cellar",
            "FAIL_STEP": "none",
            "INIT": ": init ran",
        }
        res = subprocess.run(
            ["bash", "-s"],
            input=script,
            env={**defaults, **env},
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        return res.stdout + res.stderr

    def test_covers_the_hook_and_its_service(self) -> None:
        section = self.section()
        self.assertIn("/usr/libexec/ohio-bluefin-cli-migrate", section)
        self.assertIn("ohio-bluefin-cli-migrate.service", section)

    def test_payload_without_the_hook_runs_the_copied_one(self) -> None:
        for path in (SCRIPT, SERVICE):
            shutil.copyfile(path, self.copies / path.name)
        # TRIED=0: the copied unit was not there at login, and that is no failure.
        output = self.prove(self.home / "missing", OHIO_SYSTEM_PROOF="optional", TRIED="0")
        self.assertIn("fails=0", output)
        self.assertIn(
            "note: the installed payload predates ohio-bluefin-cli-migrate; testing this "
            "checkout's copy, so its start at login is not proven here",
            output,
        )
        self.assertNotIn("at login: Result", output)
        self.assertIn("moved the experimental-tap install to tuna-os/tap", output)
        self.assertIn("exactly one greeting", output)
        # Only the hook's path differs from the image's unit.
        self.assertEqual(
            (self.home / "used").read_text(encoding="utf-8"),
            SERVICE.read_text(encoding="utf-8").replace(
                "ExecStart=/usr/libexec/", f"ExecStart={self.copies}/"
            ),
        )
        # Removed again, and systemd told so.
        self.assertEqual(list((self.home / ".config/systemd/user").iterdir()), [])
        self.assertEqual((self.home / "reloads").read_text(), "reload\nreload\n")
        self.assertFalse((self.home / "loaded").exists())

    def test_payload_without_the_hook_fails_without_the_copies(self) -> None:
        missing = self.home / "missing"
        for present in (None, SCRIPT, SERVICE):
            with self.subTest(present=present and present.name):
                for old in self.copies.iterdir():
                    old.unlink()
                if present:
                    shutil.copyfile(present, self.copies / present.name)
                output = self.prove(missing, OHIO_SYSTEM_PROOF="optional")
                self.assertIn("could not be copied", output)
                self.assertIn("fails=1", output)

    def test_required_mode_fails_without_the_hook(self) -> None:
        for path in (SCRIPT, SERVICE):
            shutil.copyfile(path, self.copies / path.name)
        output = self.prove(self.home / "missing", OHIO_SYSTEM_PROOF="required")
        self.assertIn("is not installed", output)
        self.assertIn("fails=1", output)

    def test_host_copies_the_hook_and_its_service(self) -> None:
        host = PROOF.read_text(encoding="utf-8").split("<<'GUEST'")[0]
        for path in (SCRIPT, SERVICE):
            self.assertRegex(host, rf"(?m)[ /]{re.escape(path.name)}(;| |$)")
        self.assertIn("$HERE/../files/tuna/bluefin-cli-migrate/", host)

    def test_passes_on_a_moved_install_with_one_greeting(self) -> None:
        output = self.prove()
        self.assertIn("fails=0", output)
        self.assertIn("moved the experimental-tap install to tuna-os/tap", output)
        self.assertIn("exactly one greeting", output)
        self.assertEqual((self.home / ".bashrc").read_text(), "# mine\n")
        # The image's own unit is used: no copy is installed.
        self.assertFalse((self.home / "reloads").exists())

    def test_fails_on_a_second_greeting(self) -> None:
        output = self.prove(INIT="bluefin-cli motd show")
        self.assertIn("FAIL: an interactive login shell greeted 2 times", output)
        self.assertIn("fails=1", output)

    def test_fails_when_init_prints_nothing(self) -> None:
        self.assertIn("fails=1", self.prove(INIT=""))

    def test_service_never_tried_or_failed(self) -> None:
        self.assertIn("FAIL: the user manager never tried", self.prove(TRIED="0"))
        self.assertIn("fails=1", self.prove(MAIN_STATUS="1"))

    def test_only_a_missing_cellar_may_leave_the_condition_unmet(self) -> None:
        output = self.prove(CONDITION="no")
        self.assertIn("did not exist at login", output)
        self.assertIn("fails=0", output)
        output = self.prove(CONDITION="no", UNMET="ConditionUser !@system")
        self.assertIn("fails=1", output)

    def test_network_failure_only_warns(self) -> None:
        for step in ("tap", "fetch"):
            with self.subTest(step=step):
                output = self.prove(FAIL_STEP=step)
                self.assertIn("warning: not proven, network", output)
                self.assertIn("fails=0", output)

    def test_other_migration_failures_fail_with_the_journal(self) -> None:
        output = self.prove(FAIL_STEP="install")
        self.assertIn("fails=1", output)
        self.assertIn("    | ohio-bluefin-cli-migrate: could not install", output)

    def test_no_homebrew_skips_the_switched_machine_case(self) -> None:
        (self.prefix / "Cellar").rmdir()
        output = self.prove(CONDITION="no")
        self.assertIn("skipped: the switched-machine case", output)
        self.assertIn("fails=0", output)


class PlainInstallHarnessTests(unittest.TestCase):
    """What lets the plain-install run reach the system proof."""

    def test_desktop_proof_dismisses_the_welcome_dialog(self) -> None:
        text = DESKTOP_PROOF.read_text(encoding="utf-8")
        before, after = text.split("systemd-run --user", 1)
        idle = before.index("gsettings set org.gnome.desktop.session idle-delay 0")
        escape = before.index('monitor "sendkey esc"')
        self.assertLess(before.index("\nsleep 20\n"), idle)
        self.assertLess(idle, escape)
        self.assertLess(escape, before.index('bash "$HERE/branding-proof.sh"'))
        # Again after each failed OCR attempt.
        self.assertRegex(after, r'monitor "sendkey esc"\n    sleep 5\ndone')

    def test_system_proof_runs_after_an_unrelated_failure(self) -> None:
        text = PLAIN_WORKFLOW.read_text(encoding="utf-8")
        condition = re.search(r"\n        id: system_proof\n(?: +#.*\n)*        if: (.*)\n", text)
        self.assertIsNotNone(condition)
        self.assertEqual(
            condition[1], "${{ !cancelled() && steps.plain_test.outcome == 'success' }}"
        )


if __name__ == "__main__":
    unittest.main()
