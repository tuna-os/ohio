#!/usr/bin/env python3
"""Regression tests for Ohio's offline-honest Flatpak preinstall and retry."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DROPIN_DIR = ROOT / "files/service-overrides/flatpak-preinstall.service.d"
OFFLINE_DROPIN = DROPIN_DIR / "offline-retry.conf"
PREINSTALL_WRAPPER = ROOT / "files/service-overrides/flatpak-preinstall/ohio-flatpak-preinstall"
NM_DISPATCHER = ROOT / "files/service-overrides/NetworkManager/dispatcher.d/80-ohio-flatpak-preinstall"
FIRSTBOOT_BST = ROOT / "elements/bluefin/firstboot-services.bst"
DAEMON_PY = ROOT / "files/live-iso/installer/daemon.py"
INSTALLER_UI_PY = ROOT / "files/live-iso/installer/ui/installer.py"

CORE_APPS = (
    "org.mozilla.firefox",
    "io.github.kolunmi.Bazaar",
    "org.tunaos.blueshell",
)

FAKE_FLATPAK = r'''#!/usr/bin/env python3
import json
import os
import pathlib
import sys

state_path = pathlib.Path(os.environ["FAKE_FLATPAK_STATE"])
state = json.loads(state_path.read_text(encoding="utf-8"))
args = sys.argv[1:]
calls_log = pathlib.Path(os.environ["FAKE_FLATPAK_CALLS"])
with calls_log.open("a", encoding="utf-8") as fh:
    fh.write(" ".join(args) + "\n")

cmd = args[0] if args else ""
if cmd == "preinstall":
    if "--help" in args:
        print("Usage: flatpak preinstall")
        sys.exit(0)
    if state.get("preinstall_exit", 0) != 0:
        print("error: preinstall failed", file=sys.stderr)
        sys.exit(state["preinstall_exit"])
    if not state.get("online", False):
        # Reproduce upstream flatpak preinstall offline behavior: skip
        # unreachable remote refs and return success for empty transaction.
        print("Nothing to do.")
        sys.exit(0)
    to_install = state.get("install_on_online", [])
    installed = list(state.get("installed", []))
    for ref in to_install:
        if ref not in installed:
            installed.append(ref)
    state["installed"] = installed
    state_path.write_text(json.dumps(state), encoding="utf-8")
    sys.exit(0)

if cmd == "list":
    for ref in state.get("installed", []):
        print(ref)
    sys.exit(0)

if cmd == "remotes":
    for remote in state.get("remotes", []):
        print(remote)
    sys.exit(0)

if cmd == "remote-ls":
    remote = args[-1] if args else ""
    if not state.get("online", False):
        print(f"error: Unable to load summary from remote {remote}: Network is unreachable", file=sys.stderr)
        sys.exit(1)
    for ref in state.get("remote_refs", {}).get(remote, []):
        print(ref)
    sys.exit(0)

sys.exit(0)
'''

FAKE_SYSTEMCTL = r'''#!/usr/bin/env python3
import json
import os
import pathlib
import subprocess
import sys

state_path = pathlib.Path(os.environ["FAKE_SYSTEMCTL_STATE"])
calls_log = pathlib.Path(os.environ["FAKE_SYSTEMCTL_CALLS"])
state = json.loads(state_path.read_text(encoding="utf-8"))
args = sys.argv[1:]
with calls_log.open("a", encoding="utf-8") as fh:
    fh.write(" ".join(args) + "\n")

cmd = args[0] if args else ""
if cmd == "show":
    unit = args[1] if len(args) > 1 else ""
    u = state.get("units", {}).get(unit, {"LoadState": "not-found"})
    props = []
    for a in args[2:]:
        if a.startswith("--property="):
            props.extend(a.split("=", 1)[1].split(","))
    if "--value" in args and len(props) == 1:
        print(u.get(props[0], ""))
    else:
        for p in props:
            print(f"{p}={u.get(p, '')}")
    sys.exit(0)

if cmd == "reset-failed":
    unit = args[1] if len(args) > 1 else ""
    u = state.get("units", {}).get(unit)
    if u and u.get("ActiveState") == "failed":
        u["ActiveState"] = "inactive"
        u["SubState"] = "dead"
        u["Result"] = "success"
        state_path.write_text(json.dumps(state), encoding="utf-8")
    sys.exit(0)

if cmd in ("start", "restart"):
    unit = args[-1]
    u = state.get("units", {}).get(unit)
    if not u or u.get("LoadState") != "loaded":
        sys.exit(1)
    exec_cmd = u.get("ExecStart", [])
    proc = subprocess.run(exec_cmd, env=os.environ, capture_output=True, text=True, check=False)
    u["ExecMainStartTimestampMonotonic"] = str(int(u.get("ExecMainStartTimestampMonotonic", "0")) + 1)
    if proc.returncode == 0:
        u["ActiveState"] = "active"
        u["SubState"] = "exited"
        u["Result"] = "success"
    else:
        u["ActiveState"] = "failed"
        u["SubState"] = "failed"
        u["Result"] = "exit-code"
    state_path.write_text(json.dumps(state), encoding="utf-8")
    sys.exit(proc.returncode)

sys.exit(0)
'''


def parse_systemd_dropin(path: Path) -> dict[str, list[tuple[str, str]]]:
    sections: dict[str, list[tuple[str, str]]] = {}
    current = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections.setdefault(current, [])
        elif "=" in line:
            k, v = line.split("=", 1)
            sections.setdefault(current, []).append((k.strip(), v.strip()))
    return sections


class FlatpakPreinstallRetryTests(unittest.TestCase):
    def _setup_env(self, temp: Path, flatpak_state: dict, extra_preinstalls: dict[str, str] | None = None):
        bindir = temp / "bin"
        bindir.mkdir(exist_ok=True)
        fake_flatpak = bindir / "flatpak"
        fake_flatpak.write_text(FAKE_FLATPAK, encoding="utf-8")
        fake_flatpak.chmod(0o755)

        fake_systemctl = bindir / "systemctl"
        fake_systemctl.write_text(FAKE_SYSTEMCTL, encoding="utf-8")
        fake_systemctl.chmod(0o755)

        usr_pre = temp / "usr/share/flatpak/preinstall.d"
        etc_pre = temp / "etc/flatpak/preinstall.d"
        usr_pre.mkdir(parents=True, exist_ok=True)
        etc_pre.mkdir(parents=True, exist_ok=True)

        # Real Blueshell declaration from the repo + Firefox + Bazaar.
        shutil.copy(
            ROOT / "files/tuna/blueshell/org.tunaos.blueshell.preinstall",
            usr_pre / "org.tunaos.blueshell.preinstall",
        )
        (usr_pre / "org.mozilla.firefox.preinstall").write_text(
            "[Flatpak Preinstall org.mozilla.firefox]\nBranch=stable\nIsRuntime=false\n",
            encoding="utf-8",
        )
        (usr_pre / "io.github.kolunmi.Bazaar.preinstall").write_text(
            "[Flatpak Preinstall io.github.kolunmi.Bazaar]\nBranch=stable\nIsRuntime=false\n",
            encoding="utf-8",
        )
        for name, content in (extra_preinstalls or {}).items():
            (usr_pre / name).write_text(content, encoding="utf-8")

        fp_state = temp / "flatpak-state.json"
        fp_state.write_text(json.dumps(flatpak_state), encoding="utf-8")
        fp_calls = temp / "flatpak-calls.log"
        fp_calls.write_text("", encoding="utf-8")

        sc_state = temp / "systemctl-state.json"
        sc_calls = temp / "systemctl-calls.log"
        sc_calls.write_text("", encoding="utf-8")

        env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ.get('PATH', '')}",
            "FAKE_FLATPAK_STATE": str(fp_state),
            "FAKE_FLATPAK_CALLS": str(fp_calls),
            "FAKE_SYSTEMCTL_STATE": str(sc_state),
            "FAKE_SYSTEMCTL_CALLS": str(sc_calls),
            "OHIO_FLATPAK_PREINSTALL_USR_DIR": str(usr_pre),
            "OHIO_FLATPAK_PREINSTALL_ETC_DIR": str(etc_pre),
            "OHIO_FLATPAK_PREINSTALL_STATE": str(temp / "var/lib/ohio/flatpak-preinstall-state.json"),
            "OHIO_FLATPAK_REPO_CONFIG": str(temp / "var/lib/flatpak/repo/config"),
        }
        return env, fp_state, fp_calls, sc_state, sc_calls, etc_pre

    def _real_execstart_target(self) -> Path:
        self.assertTrue(OFFLINE_DROPIN.is_file(), f"Missing drop-in: {OFFLINE_DROPIN}")
        sections = parse_systemd_dropin(OFFLINE_DROPIN)
        exec_starts = [v for k, v in sections.get("Service", []) if k == "ExecStart"]
        self.assertGreaterEqual(len(exec_starts), 2)
        self.assertEqual(exec_starts[0], "")
        self.assertEqual(exec_starts[1], "/usr/libexec/ohio-flatpak-preinstall")
        self.assertTrue(PREINSTALL_WRAPPER.is_file(), f"Missing wrapper: {PREINSTALL_WRAPPER}")
        return PREINSTALL_WRAPPER

    def test_network_online_ordering_and_element_packaging(self) -> None:
        self.assertTrue(OFFLINE_DROPIN.is_file(), f"Missing drop-in: {OFFLINE_DROPIN}")
        sections = parse_systemd_dropin(OFFLINE_DROPIN)
        unit_entries = sections.get("Unit", [])
        self.assertIn(("Wants", "network-online.target"), unit_entries)
        self.assertIn(("After", "network-online.target"), unit_entries)
        svc_entries = sections.get("Service", [])
        self.assertIn(("RemainAfterExit", "yes"), svc_entries)
        self._real_execstart_target()

        self.assertTrue(NM_DISPATCHER.is_file(), f"Missing dispatcher: {NM_DISPATCHER}")
        element = FIRSTBOOT_BST.read_text(encoding="utf-8")
        self.assertIn("flatpak-preinstall.service.d/offline-retry.conf", element)
        self.assertIn("/usr/libexec/ohio-flatpak-preinstall", element)
        self.assertIn("/usr/lib/NetworkManager/dispatcher.d/80-ohio-flatpak-preinstall", element)
        self.assertIn("components/python3.bst", element)

    def test_offline_first_boot_nothing_to_do_fails_nonzero(self) -> None:
        wrapper = self._real_execstart_target()
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, fp_state, fp_calls, _, _, _ = self._setup_env(
                temp,
                {
                    "online": False,
                    "installed": [],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [
                            "app/org.mozilla.firefox/x86_64/stable",
                            "app/io.github.kolunmi.Bazaar/x86_64/stable",
                        ],
                        "flatpark": [
                            "app/org.tunaos.blueshell/x86_64/stable",
                        ],
                    },
                },
            )
            proc = subprocess.run(
                [str(wrapper)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("preinstall -y", fp_calls.read_text(encoding="utf-8"))
            self.assertFalse(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).exists())

            # Even a minimal fake flatpak that only prints "Nothing to do." and
            # exits 0 (with empty output for list/remotes) must still fail.
            minimal_bin = temp / "minimal-bin"
            minimal_bin.mkdir()
            minimal_fp = minimal_bin / "flatpak"
            minimal_fp.write_text(
                '#!/bin/sh\nif [ "$1" = "preinstall" ]; then echo "Nothing to do."; fi\nexit 0\n',
                encoding="utf-8",
            )
            minimal_fp.chmod(0o755)
            minimal_env = {**env, "PATH": str(minimal_bin)}
            proc_min = subprocess.run(
                [str(wrapper)],
                env=minimal_env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertNotEqual(proc_min.returncode, 0, proc_min.stdout + proc_min.stderr)

    def test_connectivity_triggered_retry_installs_core_apps_without_reboot(self) -> None:
        wrapper = self._real_execstart_target()
        self.assertTrue(NM_DISPATCHER.is_file(), f"Missing dispatcher: {NM_DISPATCHER}")
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, fp_state, fp_calls, sc_state, sc_calls, _ = self._setup_env(
                temp,
                {
                    "online": False,
                    "installed": [],
                    "install_on_online": core_refs,
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": core_refs[:2],
                        "flatpark": core_refs[2:],
                    },
                },
            )
            sc_state.write_text(
                json.dumps(
                    {
                        "units": {
                            "flatpak-preinstall.service": {
                                "LoadState": "loaded",
                                "ActiveState": "inactive",
                                "SubState": "dead",
                                "Result": "success",
                                "ExecMainStartTimestampMonotonic": "0",
                                "ExecStart": [str(wrapper)],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )

            # 1. Boot starts offline: systemd runs flatpak-preinstall.service and
            # it fails honestly instead of recording success.
            boot_run = subprocess.run(
                ["systemctl", "start", "flatpak-preinstall.service"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertNotEqual(boot_run.returncode, 0)
            unit_after_boot = json.loads(sc_state.read_text(encoding="utf-8"))["units"]["flatpak-preinstall.service"]
            self.assertEqual(unit_after_boot["ActiveState"], "failed")

            # Simulate StartLimitBurst exhausted during boot retries.
            unit_after_boot["Result"] = "start-limit-hit"
            sc_state.write_text(json.dumps({"units": {"flatpak-preinstall.service": unit_after_boot}}), encoding="utf-8")

            # 2. Offline / loopback / down NM events must not trigger a retry.
            sc_calls.write_text("", encoding="utf-8")
            for args, cstate in (
                (["lo", "up"], "FULL"),
                (["wlan0", "down"], "NONE"),
                (["", "connectivity-change"], "NONE"),
                (["", "connectivity-change"], "PORTAL"),
            ):
                r = subprocess.run(
                    [str(NM_DISPATCHER), *args],
                    env={**env, "CONNECTIVITY_STATE": cstate},
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=15,
                )
                self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("start ", sc_calls.read_text(encoding="utf-8"))

            # 3. Network arrives (without reboot!): connectivity-change FULL
            # triggers reset-failed + start --no-block and installs all three apps.
            fp = json.loads(fp_state.read_text(encoding="utf-8"))
            fp["online"] = True
            fp_state.write_text(json.dumps(fp), encoding="utf-8")

            r_online = subprocess.run(
                [str(NM_DISPATCHER), "", "connectivity-change"],
                env={**env, "CONNECTIVITY_STATE": "FULL"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r_online.returncode, 0, r_online.stdout + r_online.stderr)

            calls_text = sc_calls.read_text(encoding="utf-8")
            self.assertIn("reset-failed flatpak-preinstall.service", calls_text)
            self.assertIn("start --no-block flatpak-preinstall.service", calls_text)

            installed = json.loads(fp_state.read_text(encoding="utf-8"))["installed"]
            for ref in core_refs:
                self.assertIn(ref, installed)

            unit_after_online = json.loads(sc_state.read_text(encoding="utf-8"))["units"]["flatpak-preinstall.service"]
            self.assertEqual(unit_after_online["ActiveState"], "active")
            self.assertEqual(unit_after_online["Result"], "success")

            # 4. Subsequent network events after completion are a no-op.
            sc_calls.write_text("", encoding="utf-8")
            r_again = subprocess.run(
                [str(NM_DISPATCHER), "eth0", "up"],
                env={**env, "CONNECTIVITY_STATE": "FULL"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r_again.returncode, 0)
            self.assertNotIn("start ", sc_calls.read_text(encoding="utf-8"))

    def test_interface_up_retry_and_masked_unit_behavior(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, fp_state, _, sc_state, sc_calls, _ = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": core_refs,
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {"flathub": core_refs[:2], "flatpark": core_refs[2:]},
                },
            )
            # Failed service retried via interface `up` when NM connectivity check
            # URI is disabled (CONNECTIVITY_STATE=UNKNOWN).
            sc_state.write_text(
                json.dumps(
                    {
                        "units": {
                            "flatpak-preinstall.service": {
                                "LoadState": "loaded",
                                "ActiveState": "failed",
                                "SubState": "failed",
                                "Result": "exit-code",
                                "ExecMainStartTimestampMonotonic": "10",
                                "ExecStart": [str(wrapper)],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            r = subprocess.run(
                [str(NM_DISPATCHER), "wlan0", "up"],
                env={**env, "CONNECTIVITY_STATE": "UNKNOWN"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(
                set(json.loads(fp_state.read_text(encoding="utf-8"))["installed"]),
                set(core_refs),
            )

            # Masked unit (live ISO) must be ignored.
            sc_calls.write_text("", encoding="utf-8")
            sc_state.write_text(
                json.dumps({"units": {"flatpak-preinstall.service": {"LoadState": "masked"}}}),
                encoding="utf-8",
            )
            r_masked = subprocess.run(
                [str(NM_DISPATCHER), "eth0", "up"],
                env={**env, "CONNECTIVITY_STATE": "FULL"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r_masked.returncode, 0)
            self.assertNotIn("start ", sc_calls.read_text(encoding="utf-8"))

    def test_unpublished_ref_and_user_removal_and_etc_override(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            agents_text = (ROOT / "files/tuna/agents/org.tunaos.Agents.preinstall").read_text(encoding="utf-8")
            env, fp_state, _, _, _, etc_pre = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": core_refs,
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": core_refs[:2],
                        "flatpark": core_refs[2:],  # org.tunaos.Agents not published yet
                    },
                },
                extra_preinstalls={"org.tunaos.Agents.preinstall": agents_text},
            )
            # Online boot: Firefox/Bazaar/Blueshell install, Agents isn't on FlatPark -> succeeds.
            r1 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)

            # User later uninstalls Blueshell, then boots offline -> must succeed (respect opt-out).
            fp = json.loads(fp_state.read_text(encoding="utf-8"))
            fp["online"] = False
            fp["installed"] = core_refs[:2]
            fp_state.write_text(json.dumps(fp), encoding="utf-8")
            r2 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

            # /etc override with Install=false or empty file excludes a brand new entry.
            (Path(env["OHIO_FLATPAK_PREINSTALL_USR_DIR"]) / "org.example.OptedOut.preinstall").write_text(
                "[Flatpak Preinstall org.example.OptedOut]\nBranch=stable\nIsRuntime=false\n",
                encoding="utf-8",
            )
            (etc_pre / "org.example.OptedOut.preinstall").write_text(
                "[Flatpak Preinstall org.example.OptedOut]\nInstall=false\n",
                encoding="utf-8",
            )
            r3 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)

            # Real flatpak preinstall error must fail non-zero.
            fp["preinstall_exit"] = 2
            fp_state.write_text(json.dumps(fp), encoding="utf-8")
            r4 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertNotEqual(r4.returncode, 0)

    def test_live_installer_uses_ohio_preinstall_and_keeps_notices(self) -> None:
        daemon = DAEMON_PY.read_text(encoding="utf-8")
        fn = daemon[daemon.index("def start_flatpak_preinstall("):daemon.index("def end_users(")]
        self.assertIn("/usr/libexec/ohio-flatpak-preinstall", fn)

        ui = INSTALLER_UI_PY.read_text(encoding="utf-8")
        self.assertIn("def apps_state():", ui)
        for state in ("'installing'", "'done'", "'failed'"):
            self.assertIn(state, ui)

    def test_state_file_permissions_are_owner_only(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, _, _, _, _, _ = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": core_refs,
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": core_refs[:2],
                        "flatpark": core_refs[2:],
                    },
                },
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            state_path = Path(env["OHIO_FLATPAK_PREINSTALL_STATE"])
            self.assertTrue(state_path.is_file())
            self.assertEqual(stat.S_IMODE(state_path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
