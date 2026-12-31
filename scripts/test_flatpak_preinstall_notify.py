#!/usr/bin/env python3
"""Offline tests for first-boot Flatpak preinstall user notifications."""
from __future__ import annotations

import configparser
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PREINSTALL_DIR = ROOT / "files/service-overrides/flatpak-preinstall"
PREINSTALL_WRAPPER = PREINSTALL_DIR / "ohio-flatpak-preinstall"
NOTIFY_SCRIPT = PREINSTALL_DIR / "ohio-flatpak-preinstall-notify"
NOTIFY_SERVICE = PREINSTALL_DIR / "ohio-flatpak-preinstall-notify.service"
SHARED_HELPER = PREINSTALL_DIR / "ohio_flatpak_preinstall.py"
FIRSTBOOT_BST = ROOT / "elements/bluefin/firstboot-services.bst"
JUSTFILE = ROOT / "Justfile"

FAKE_SYSTEMCTL = r'''#!/usr/bin/env python3
import json
import os
import pathlib
import sys

state_path = pathlib.Path(os.environ["FAKE_SYSTEMCTL_STATE"])
calls_path = pathlib.Path(os.environ["FAKE_SYSTEMCTL_CALLS"])
args = sys.argv[1:]
with calls_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")

state = json.loads(state_path.read_text(encoding="utf-8"))
seq = state.get("sequence", [])
idx = state.get("index", 0)
if seq:
    current = seq[min(idx, len(seq) - 1)]
    if args and args[0] == "show":
        state["index"] = idx + 1
        state_path.write_text(json.dumps(state), encoding="utf-8")
else:
    current = state.get("unit", {"LoadState": "not-found"})

if args and args[0] == "show":
    props = []
    for a in args[2:]:
        if a.startswith("--property="):
            props.extend(a.split("=", 1)[1].split(","))
    for p in props:
        print(f"{p}={current.get(p, '')}")
    sys.exit(0)
sys.exit(0)
'''

FAKE_FLATPAK = r'''#!/usr/bin/env python3
import json
import os
import pathlib
import sys

state_path = pathlib.Path(os.environ["FAKE_FLATPAK_STATE"])
calls_path = pathlib.Path(os.environ["FAKE_FLATPAK_CALLS"])
args = sys.argv[1:]
with calls_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({
        "args": args,
        "lc_all": os.environ.get("LC_ALL", ""),
        "fancy": os.environ.get("FLATPAK_FANCY_OUTPUT", ""),
    }) + "\n")

state = json.loads(state_path.read_text(encoding="utf-8"))
seq = state.get("list_sequence", [])
idx = state.get("index", 0)
if seq:
    refs = seq[min(idx, len(seq) - 1)]
    state["index"] = idx + 1
    state_path.write_text(json.dumps(state), encoding="utf-8")
else:
    refs = state.get("installed", [])

want_app = "--app" in args
want_runtime = "--runtime" in args
for raw in refs:
    kind, ref_id, _arch, branch = raw.split("/")
    if want_app and not want_runtime and kind != "app":
        continue
    if want_runtime and not want_app and kind != "runtime":
        continue
    print(f"{ref_id}\t{branch}")
sys.exit(0)
'''

FAKE_GDBUS = r'''#!/usr/bin/env python3
import json
import os
import pathlib
import sys

state_path = pathlib.Path(os.environ["FAKE_GDBUS_STATE"])
calls_path = pathlib.Path(os.environ["FAKE_GDBUS_CALLS"])
args = sys.argv[1:]
with calls_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")

state = json.loads(state_path.read_text(encoding="utf-8"))
if args and args[0] == "wait":
    if "--" in args[1:]:
        dd_idx = args.index("--", 1)
        for opt_like in args[1:dd_idx]:
            if opt_like.startswith("-") and opt_like not in ("--session", "--system", "--timeout") and not opt_like.startswith("--timeout="):
                print(f"Unknown option {opt_like}", file=sys.stderr)
                sys.exit(1)
    sys.exit(state.get("wait_exit", 0))

if args and args[0] == "call":
    if state.get("call_exit", 0) != 0:
        sys.exit(state["call_exit"])
    if "--method" not in args:
        print("Missing --method", file=sys.stderr)
        sys.exit(1)
    method_idx = args.index("--method")
    if "--" in args[:method_idx]:
        print("Unexpected -- before --method", file=sys.stderr)
        sys.exit(1)
    # Mimic gdbus(1) option parsing: any argument starting with '-' after
    # --method <name> is rejected as an unknown option unless '--' precedes it.
    tail = args[method_idx + 2 :]
    if "--" in tail:
        dd_idx = tail.index("--")
        for opt_like in tail[:dd_idx]:
            if opt_like.startswith("-"):
                print(f"Unknown option {opt_like}", file=sys.stderr)
                sys.exit(1)
        params = tail[dd_idx + 1 :]
    else:
        for opt_like in tail:
            if opt_like.startswith("-"):
                print(f"Unknown option {opt_like}", file=sys.stderr)
                sys.exit(1)
        params = tail
    if len(params) < 8:
        print("Incorrect number of arguments", file=sys.stderr)
        sys.exit(1)
    replaces_id = int(params[1])
    if replaces_id == 0:
        nid = state.get("next_id", 42)
        state["next_id"] = nid + 1
        state_path.write_text(json.dumps(state), encoding="utf-8")
    else:
        nid = replaces_id
    print(f"(uint32 {nid},)")
    sys.exit(0)
sys.exit(0)
'''


def load_script_module(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    writes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    sys.modules[loader.name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = writes
        sys.modules.pop(loader.name, None)
    return module


def parse_gdbus_notify_calls(calls_path: Path) -> list[dict[str, object]]:
    if not calls_path.exists():
        return []
    notifications: list[dict[str, object]] = []
    for line in calls_path.read_text(encoding="utf-8").splitlines():
        args = json.loads(line)
        if not args or args[0] != "call":
            continue
        method_idx = args.index("--method")
        tail = args[method_idx + 2 :]
        has_double_dash = "--" in tail
        params = tail[tail.index("--") + 1 :] if has_double_dash else tail
        notifications.append(
            {
                "method": args[method_idx + 1],
                "has_double_dash": has_double_dash,
                "app_name": params[0],
                "replaces_id": params[1],
                "app_icon": params[2],
                "summary": params[3],
                "body": params[4],
                "actions": params[5],
                "hints": params[6],
                "expire_timeout": params[7],
            }
        )
    return notifications


class FlatpakPreinstallNotifyTests(unittest.TestCase):
    def _setup_env(
        self,
        temp: Path,
        systemctl_state: dict,
        flatpak_state: dict | None = None,
        gdbus_state: dict | None = None,
        usr_preinstalls: dict[str, str] | None = None,
        etc_preinstalls: dict[str, str] | None = None,
        inject_uid: str | None = "1000",
    ) -> tuple[dict[str, str], Path, Path, Path, Path]:
        bindir = temp / "bin"
        bindir.mkdir(exist_ok=True)
        for name, script in (
            ("systemctl", FAKE_SYSTEMCTL),
            ("flatpak", FAKE_FLATPAK),
            ("gdbus", FAKE_GDBUS),
        ):
            p = bindir / name
            p.write_text(script, encoding="utf-8")
            p.chmod(0o755)

        usr_pre = temp / "usr/share/flatpak/preinstall.d"
        etc_pre = temp / "etc/flatpak/preinstall.d"
        usr_pre.mkdir(parents=True, exist_ok=True)
        etc_pre.mkdir(parents=True, exist_ok=True)

        default_usr = {
            "org.mozilla.firefox.preinstall": "[Flatpak Preinstall org.mozilla.firefox]\nBranch=stable\nIsRuntime=false\n",
            "io.github.kolunmi.Bazaar.preinstall": "[Flatpak Preinstall io.github.kolunmi.Bazaar]\nBranch=stable\nIsRuntime=false\n",
            "org.tunaos.blueshell.preinstall": "[Flatpak Preinstall org.tunaos.blueshell]\nBranch=stable\nIsRuntime=false\n",
        }
        for name, content in (default_usr if usr_preinstalls is None else usr_preinstalls).items():
            (usr_pre / name).write_text(content, encoding="utf-8")
        for name, content in (etc_preinstalls or {}).items():
            (etc_pre / name).write_text(content, encoding="utf-8")

        sc_state = temp / "systemctl-state.json"
        sc_state.write_text(json.dumps(systemctl_state), encoding="utf-8")
        sc_calls = temp / "systemctl-calls.log"
        sc_calls.write_text("", encoding="utf-8")

        fp_state = temp / "flatpak-state.json"
        fp_state.write_text(json.dumps(flatpak_state or {"installed": []}), encoding="utf-8")
        fp_calls = temp / "flatpak-calls.log"
        fp_calls.write_text("", encoding="utf-8")

        gd_state = temp / "gdbus-state.json"
        gd_state.write_text(json.dumps(gdbus_state or {"next_id": 42}), encoding="utf-8")
        gd_calls = temp / "gdbus-calls.log"
        gd_calls.write_text("", encoding="utf-8")

        xdg_state = temp / "xdg-state"
        env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ.get('PATH', '')}",
            "OHIO_SYSTEMCTL_BIN": str(bindir / "systemctl"),
            "OHIO_FLATPAK_BIN": str(bindir / "flatpak"),
            "OHIO_GDBUS_BIN": str(bindir / "gdbus"),
            "OHIO_FLATPAK_PREINSTALL_USR_DIR": str(usr_pre),
            "OHIO_FLATPAK_PREINSTALL_ETC_DIR": str(etc_pre),
            "OHIO_FLATPAK_PREINSTALL_NOTIFY_POLL_INTERVAL": "0.01",
            "OHIO_GDBUS_WAIT_TIMEOUT": "5",
            "XDG_STATE_HOME": str(xdg_state),
            "FAKE_SYSTEMCTL_STATE": str(sc_state),
            "FAKE_SYSTEMCTL_CALLS": str(sc_calls),
            "FAKE_FLATPAK_STATE": str(fp_state),
            "FAKE_FLATPAK_CALLS": str(fp_calls),
            "FAKE_GDBUS_STATE": str(gd_state),
            "FAKE_GDBUS_CALLS": str(gd_calls),
        }
        if inject_uid is not None:
            env["OHIO_FLATPAK_PREINSTALL_NOTIFY_UID"] = inject_uid
        else:
            env.pop("OHIO_FLATPAK_PREINSTALL_NOTIFY_UID", None)
        return env, sc_calls, fp_calls, gd_calls, xdg_state / "ohio/flatpak-preinstall-notify.json"

    def test_element_unit_preset_and_justfile_packaging(self) -> None:
        self.assertTrue(SHARED_HELPER.is_file(), f"Missing shared helper: {SHARED_HELPER}")
        self.assertTrue(NOTIFY_SCRIPT.is_file(), f"Missing notify script: {NOTIFY_SCRIPT}")
        self.assertTrue(NOTIFY_SCRIPT.stat().st_mode & stat.S_IXUSR)
        self.assertTrue(NOTIFY_SERVICE.is_file(), f"Missing notify unit: {NOTIFY_SERVICE}")

        unit = configparser.RawConfigParser(strict=False)
        unit.optionxform = str
        unit.read(NOTIFY_SERVICE, encoding="utf-8")
        self.assertEqual(unit["Unit"]["ConditionUser"], "!@system")
        self.assertEqual(unit["Unit"]["PartOf"], "graphical-session.target")
        self.assertEqual(unit["Unit"]["After"], "graphical-session.target")
        self.assertEqual(unit["Service"]["Type"], "exec")
        self.assertIn("gdm*", unit["Service"]["ExecCondition"])
        self.assertIn("/run/gdm*", unit["Service"]["ExecCondition"])
        self.assertEqual(unit["Service"]["ExecStart"], "/usr/libexec/ohio-flatpak-preinstall-notify")
        self.assertEqual(unit["Install"]["WantedBy"], "graphical-session.target")

        element = FIRSTBOOT_BST.read_text(encoding="utf-8")
        for expected in (
            "/usr/lib/ohio/python/ohio_flatpak_preinstall.py",
            "/usr/libexec/ohio-flatpak-preinstall-notify",
            "/usr/lib/systemd/user/ohio-flatpak-preinstall-notify.service",
            "/usr/lib/systemd/user/graphical-session.target.wants/ohio-flatpak-preinstall-notify.service",
            "/usr/lib/systemd/user-preset/80-ohio-flatpak-preinstall-notify.preset",
            "enable ohio-flatpak-preinstall-notify.service",
        ):
            self.assertIn(expected, element)

        self.assertIn("scripts.test_flatpak_preinstall_notify", JUSTFILE.read_text(encoding="utf-8"))

    def test_exec_condition_and_uid_skip_greeter_and_system_users(self) -> None:
        self.assertTrue(NOTIFY_SERVICE.is_file(), f"Missing notify unit: {NOTIFY_SERVICE}")
        unit = configparser.RawConfigParser(strict=False)
        unit.optionxform = str
        unit.read(NOTIFY_SERVICE, encoding="utf-8")
        exec_cond = shlex.split(unit["Service"]["ExecCondition"])

        for user, home, expected_rc in (
            ("gdm-greeter", "/run/gdm/greeter", 1),
            ("gdm", "/var/lib/gdm", 1),
            ("alice", "/run/gdm/home", 1),
            ("alice", "/var/home/alice", 0),
        ):
            res = subprocess.run(
                exec_cond,
                env={"PATH": os.environ["PATH"], "USER": user, "HOME": home},
                check=False,
                timeout=10,
            )
            self.assertEqual(res.returncode, expected_rc, f"user={user} home={home}")

        notifier = load_script_module("ohio_flatpak_preinstall_notify_uid_test", NOTIFY_SCRIPT)
        with tempfile.TemporaryDirectory() as d:
            env, sc_calls, fp_calls, gd_calls, state_file = self._setup_env(
                Path(d),
                {"unit": {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start"}},
                inject_uid=None,
            )
            for uid in (0, 999, 60000, 60513):
                with mock.patch.dict(os.environ, env, clear=True), \
                     mock.patch.object(notifier.os, "getuid", return_value=uid):
                    rc = notifier.main()
                self.assertEqual(rc, 0, f"uid={uid}")
            self.assertEqual(sc_calls.read_text(encoding="utf-8"), "")
            self.assertEqual(fp_calls.read_text(encoding="utf-8"), "")
            self.assertEqual(gd_calls.read_text(encoding="utf-8"), "")
            self.assertFalse(state_file.exists())

            # Subprocess UID override also enforces the 1000..59999 bounds.
            r_root = subprocess.run(
                [str(NOTIFY_SCRIPT)],
                env={**env, "OHIO_FLATPAK_PREINSTALL_NOTIFY_UID": "0"},
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            self.assertEqual(r_root.returncode, 0, r_root.stderr)
            self.assertEqual(sc_calls.read_text(encoding="utf-8"), "")

    def test_silent_exit_when_active_success_or_unloaded_or_no_refs(self) -> None:
        scenarios = (
            (
                "masked",
                {"unit": {"LoadState": "masked", "ActiveState": "inactive", "SubState": "dead"}},
                None,
                None,
            ),
            (
                "already-active-success",
                {
                    "unit": {
                        "LoadState": "loaded",
                        "ActiveState": "active",
                        "SubState": "exited",
                        "Result": "success",
                        "ExecMainStartTimestampMonotonic": "123",
                    }
                },
                None,
                None,
            ),
            (
                "no-declared-refs",
                {"unit": {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start"}},
                {"org.mozilla.firefox.preinstall": "[Flatpak Preinstall org.mozilla.firefox]\nInstall=false\n"},
                None,
            ),
            (
                "pending-to-active-without-in-progress",
                {
                    "sequence": [
                        {
                            "LoadState": "loaded",
                            "ActiveState": "inactive",
                            "SubState": "dead",
                            "Result": "success",
                            "ExecMainStartTimestampMonotonic": "0",
                        },
                        {
                            "LoadState": "loaded",
                            "ActiveState": "active",
                            "SubState": "exited",
                            "Result": "success",
                            "ExecMainStartTimestampMonotonic": "50",
                        },
                    ]
                },
                None,
                None,
            ),
        )
        for label, sc_state, usr_pre, etc_pre in scenarios:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as d:
                env, _, _, gd_calls, state_file = self._setup_env(
                    Path(d), sc_state, usr_preinstalls=usr_pre, etc_preinstalls=etc_pre
                )
                r = subprocess.run(
                    [str(NOTIFY_SCRIPT)],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=15,
                )
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(gd_calls.read_text(encoding="utf-8"), "")
                self.assertFalse(state_file.exists())

    def test_progress_updates_use_replaces_id_and_complete_with_state_file(self) -> None:
        apps = [
            "app/org.mozilla.firefox/x86_64/stable",
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        with tempfile.TemporaryDirectory() as d:
            env, _, fp_calls, gd_calls, state_file = self._setup_env(
                Path(d),
                {
                    "sequence": [
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "running", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "running", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                        {"LoadState": "loaded", "ActiveState": "active", "SubState": "exited", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                    ]
                },
                flatpak_state={
                    "list_sequence": [
                        [],
                        apps[:1],
                        apps[:2],
                        apps[:3],
                    ]
                },
            )
            r = subprocess.run(
                [str(NOTIFY_SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            fp_lines = [json.loads(line) for line in fp_calls.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(fp_lines)
            self.assertTrue(all(entry["fancy"] == "0" and entry["lc_all"] == "C.UTF-8" for entry in fp_lines))
            self.assertTrue(all("--columns=application:f,branch:f" in entry["args"] for entry in fp_lines))

            raw_gdbus = [json.loads(line) for line in gd_calls.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(raw_gdbus[0][0], "wait")
            self.assertIn("org.freedesktop.Notifications", raw_gdbus[0])

            notices = parse_gdbus_notify_calls(gd_calls)
            self.assertEqual(len(notices), 5)
            self.assertEqual(notices[0]["replaces_id"], "0")
            for n in notices[1:]:
                self.assertEqual(n["replaces_id"], "42")

            for n, pct in zip(notices[:4], ("0", "33", "67", "100")):
                self.assertIn(f"<int32 {pct}>", n["hints"])
                self.assertIn('"value"', n["hints"])
                self.assertIn('"transient": <false>', n["hints"])
                self.assertIn(f"{pct}%", n["body"])

            # First progress notice is normal urgency; count updates are low so
            # they do not keep popping banners.
            self.assertNotIn('"urgency"', notices[0]["hints"])
            for n in notices[1:4]:
                self.assertIn('"urgency": <byte 0>', n["hints"])

            done = notices[-1]
            self.assertEqual(done["summary"], "Your Apps Are Ready")
            self.assertEqual(done["hints"], '{"transient": <false>}')

            self.assertTrue(state_file.is_file())
            self.assertEqual(stat.S_IMODE(state_file.stat().st_mode), 0o600)
            payload = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "completed")
            self.assertEqual(
                set(payload["completed"]),
                {
                    "app/org.mozilla.firefox/stable",
                    "app/io.github.kolunmi.Bazaar/stable",
                    "app/org.tunaos.blueshell/stable",
                },
            )

    def test_offline_waiting_to_retry_to_completion(self) -> None:
        apps = [
            "app/org.mozilla.firefox/x86_64/stable",
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        with tempfile.TemporaryDirectory() as d:
            env, _, _, gd_calls, state_file = self._setup_env(
                Path(d),
                {
                    "sequence": [
                        {"LoadState": "loaded", "ActiveState": "failed", "SubState": "failed", "Result": "exit-code", "ExecMainStartTimestampMonotonic": "5"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "auto-restart", "Result": "exit-code", "ExecMainStartTimestampMonotonic": "5"},
                        {"LoadState": "loaded", "ActiveState": "inactive", "SubState": "dead", "Result": "start-limit-hit", "ExecMainStartTimestampMonotonic": "5"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start", "Result": "success", "ExecMainStartTimestampMonotonic": "20"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "running", "Result": "success", "ExecMainStartTimestampMonotonic": "20"},
                        {"LoadState": "loaded", "ActiveState": "active", "SubState": "exited", "Result": "success", "ExecMainStartTimestampMonotonic": "20"},
                    ]
                },
                flatpak_state={
                    "list_sequence": [
                        [],
                        apps[:2],
                    ]
                },
            )
            r = subprocess.run(
                [str(NOTIFY_SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            notices = parse_gdbus_notify_calls(gd_calls)
            self.assertEqual(len(notices), 4)
            self.assertEqual(notices[0]["replaces_id"], "0")
            self.assertIn("waiting for a network connection", notices[0]["body"].lower())
            # Must not emit duplicate waiting notifications for auto-restart / inactive non-success.
            for n in notices[1:]:
                self.assertEqual(n["replaces_id"], "42")
            self.assertIn("0%", notices[1]["body"])
            self.assertIn("67%", notices[2]["body"])
            self.assertEqual(notices[0]["hints"], '{"transient": <false>}')
            self.assertNotIn('"urgency"', notices[1]["hints"])
            self.assertIn('"urgency": <byte 0>', notices[2]["hints"])
            self.assertEqual(notices[3]["summary"], "Your Apps Are Ready")
            self.assertTrue(state_file.is_file())
            self.assertEqual(stat.S_IMODE(state_file.stat().st_mode), 0o600)

    def test_shared_preinstall_d_parsing_parity(self) -> None:
        wrapper = load_script_module("ohio_preinstall_wrapper_parity", PREINSTALL_WRAPPER)
        notifier = load_script_module("ohio_preinstall_notify_parity", NOTIFY_SCRIPT)
        self.assertIs(wrapper.load_declared_refs, notifier.load_declared_refs)

        with tempfile.TemporaryDirectory() as d:
            usr_dir = Path(d) / "usr"
            etc_dir = Path(d) / "etc"
            usr_dir.mkdir()
            etc_dir.mkdir()
            (usr_dir / "org.mozilla.firefox.preinstall").write_text(
                "[Flatpak Preinstall org.mozilla.firefox]\nBranch=stable\n",
                encoding="utf-8",
            )
            (usr_dir / "org.example.Master.preinstall").write_text(
                "[Flatpak Preinstall org.example.Master]\nIsRuntime=false\n",
                encoding="utf-8",
            )
            (usr_dir / "org.example.Removed.preinstall").write_text(
                "[Flatpak Preinstall org.example.Removed]\nBranch=stable\n",
                encoding="utf-8",
            )
            (etc_dir / "00-disable.preinstall").write_text(
                "[Flatpak Preinstall org.example.Removed]\nInstall=false\n",
                encoding="utf-8",
            )
            (etc_dir / "firefox-override.preinstall").write_text(
                "[Flatpak Preinstall org.mozilla.firefox]\nBranch=beta\n",
                encoding="utf-8",
            )
            refs = notifier.load_declared_refs(usr_dir, etc_dir)
            self.assertEqual(
                {ref.key for ref in refs},
                {
                    "app/org.mozilla.firefox/beta",
                    "app/org.example.Master/master",
                },
            )

    def test_custom_unit_and_state_file_idempotency(self) -> None:
        apps = [
            "app/org.mozilla.firefox/x86_64/stable",
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        with tempfile.TemporaryDirectory() as d:
            env, sc_calls, _, gd_calls, state_file = self._setup_env(
                Path(d),
                {
                    "sequence": [
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                        {"LoadState": "loaded", "ActiveState": "active", "SubState": "exited", "Result": "success", "ExecMainStartTimestampMonotonic": "10"},
                    ]
                },
                flatpak_state={"installed": apps},
            )
            env["OHIO_FLATPAK_PREINSTALL_UNIT"] = "custom-preinstall.service"
            state_file.parent.mkdir(parents=True, exist_ok=True)
            state_file.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "completed": [
                            "app/org.mozilla.firefox/stable",
                            "app/io.github.kolunmi.Bazaar/stable",
                            "app/org.tunaos.blueshell/stable",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            # Same declared refs as already recorded -> silent exit without polling or notifying.
            r1 = subprocess.run([str(NOTIFY_SCRIPT)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertEqual(gd_calls.read_text(encoding="utf-8"), "")
            self.assertEqual(sc_calls.read_text(encoding="utf-8"), "")

            # Adding a new preinstall ref (e.g. OS upgrade) triggers notification against custom unit.
            (Path(env["OHIO_FLATPAK_PREINSTALL_USR_DIR"]) / "org.example.NewApp.preinstall").write_text(
                "[Flatpak Preinstall org.example.NewApp]\nBranch=stable\n",
                encoding="utf-8",
            )
            r2 = subprocess.run([str(NOTIFY_SCRIPT)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            sc_args = [json.loads(line) for line in sc_calls.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(all(args[1] == "custom-preinstall.service" for args in sc_args))
            notices = parse_gdbus_notify_calls(gd_calls)
            self.assertEqual(len(notices), 2)
            self.assertEqual(notices[0]["replaces_id"], "0")
            self.assertEqual(notices[1]["replaces_id"], "42")
            self.assertEqual(notices[-1]["summary"], "Your Apps Are Ready")

    def test_gdbus_call_expire_timeout_cannot_be_parsed_as_option(self) -> None:
        notifier = load_script_module("ohio_flatpak_preinstall_notify_gdbus_test", NOTIFY_SCRIPT)
        with tempfile.TemporaryDirectory() as d:
            env, _, _, gd_calls, _ = self._setup_env(Path(d), {"unit": {"LoadState": "not-found"}})
            with mock.patch.dict(os.environ, env, clear=True):
                ok, nid = notifier.send_notification(
                    env["OHIO_GDBUS_BIN"],
                    0,
                    "Installing Default Apps",
                    "Installed 0 of 3 apps (0%).",
                    '{"value": <int32 0>, "transient": <true>}',
                )
            self.assertTrue(ok)
            self.assertEqual(nid, 42)
            notices = parse_gdbus_notify_calls(gd_calls)
            self.assertEqual(len(notices), 1)
            notice = notices[0]
            # Negative expire_timeout (-1 = server default) must be guarded by
            # `--` before positional arguments so gdbus does not parse it as an option.
            self.assertTrue(
                notice["has_double_dash"] or not str(notice["expire_timeout"]).startswith("-"),
                f"expire_timeout {notice['expire_timeout']!r} would be parsed as a gdbus option",
            )

    def test_pending_timeout_exits_cleanly_when_unit_never_starts(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            env, sc_calls, fp_calls, gd_calls, state_file = self._setup_env(
                Path(d),
                {
                    "unit": {
                        "LoadState": "loaded",
                        "ActiveState": "inactive",
                        "SubState": "dead",
                        "Result": "success",
                        "ExecMainStartTimestampMonotonic": "0",
                    }
                },
            )
            env["OHIO_FLATPAK_PREINSTALL_NOTIFY_PENDING_TIMEOUT"] = "0.05"
            r = subprocess.run(
                [str(NOTIFY_SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=3,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertGreaterEqual(len(sc_calls.read_text(encoding="utf-8").splitlines()), 2)
            self.assertEqual(fp_calls.read_text(encoding="utf-8"), "")
            self.assertEqual(gd_calls.read_text(encoding="utf-8"), "")
            self.assertFalse(state_file.exists())

    def test_reset_failed_inactive_success_gap_does_not_falsely_complete(self) -> None:
        apps = [
            "app/org.mozilla.firefox/x86_64/stable",
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        with tempfile.TemporaryDirectory() as d:
            env, _, _, gd_calls, state_file = self._setup_env(
                Path(d),
                {
                    "sequence": [
                        {"LoadState": "loaded", "ActiveState": "failed", "SubState": "failed", "Result": "exit-code", "ExecMainStartTimestampMonotonic": "5"},
                        {"LoadState": "loaded", "ActiveState": "inactive", "SubState": "dead", "Result": "success", "ExecMainStartTimestampMonotonic": "5"},
                        {"LoadState": "loaded", "ActiveState": "activating", "SubState": "start", "Result": "success", "ExecMainStartTimestampMonotonic": "20"},
                        {"LoadState": "loaded", "ActiveState": "active", "SubState": "exited", "Result": "success", "ExecMainStartTimestampMonotonic": "20"},
                    ]
                },
                flatpak_state={"list_sequence": [[]]},
            )
            r = subprocess.run(
                [str(NOTIFY_SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            notices = parse_gdbus_notify_calls(gd_calls)
            self.assertEqual(len(notices), 3)
            self.assertIn("waiting for a network connection", str(notices[0]["body"]).lower())
            self.assertEqual(notices[1]["summary"], "Installing Default Apps")
            self.assertEqual(notices[2]["summary"], "Your Apps Are Ready")
            self.assertTrue(state_file.is_file())


if __name__ == "__main__":
    unittest.main()
