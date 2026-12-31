#!/usr/bin/env python3
"""Regression tests for Ohio's offline-honest Flatpak preinstall and retry."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
DROPIN_DIR = ROOT / "files/service-overrides/flatpak-preinstall.service.d"
OFFLINE_DROPIN = DROPIN_DIR / "offline-retry.conf"
PREINSTALL_WRAPPER = ROOT / "files/service-overrides/flatpak-preinstall/ohio-flatpak-preinstall"
NM_DISPATCHER = ROOT / "files/service-overrides/NetworkManager/dispatcher.d/80-ohio-flatpak-preinstall"
FIRSTBOOT_BST = ROOT / "elements/bluefin/firstboot-services.bst"
DAEMON_PY = ROOT / "files/live-iso/installer/daemon.py"
INSTALLER_UI_PY = ROOT / "files/live-iso/installer/ui/installer.py"
LIVE_ISO_DOC = ROOT / "docs/live-iso.md"
CLEANUP_DROPIN = DROPIN_DIR / "unused-cleanup.conf"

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

def read_preinstalled():
    cfg = pathlib.Path(os.environ["OHIO_FLATPAK_REPO_CONFIG"])
    current = []
    for line in cfg.read_text(encoding="utf-8").splitlines() if cfg.exists() else []:
        if line.startswith("xa.preinstalled="):
            current = [x for x in line.split("=", 1)[1].split(";") if x]
    return current

def record_preinstalled(refs):
    """Mimic flatpak_dir_deploy(): append to xa.preinstalled in the repo config."""
    cfg = pathlib.Path(os.environ["OHIO_FLATPAK_REPO_CONFIG"])
    current = read_preinstalled()
    for ref in refs:
        if ref not in current:
            current.append(ref)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        "[core]\nrepo_version=1\nmode=bare-user-only\n"
        "xa.preinstalled=" + ";".join(sorted(current)) + "\n",
        encoding="utf-8",
    )

def parse_ref(raw):
    parts = raw.split("/")
    if len(parts) == 4 and parts[0] in ("app", "runtime"):
        return parts[0], parts[1], parts[2], parts[3]
    raise ValueError(f"test fixture ref must be 4-part: {raw!r}")

def format_rows(raw_refs, args):
    columns = None
    want_app = "--app" in args
    want_runtime = "--runtime" in args
    for a in args:
        if a.startswith("--columns="):
            columns = [c.split(":", 1)[0] for c in a.split("=", 1)[1].split(",")]
    rows = []
    for raw in raw_refs:
        kind, ref_id, arch, branch = parse_ref(raw)
        if want_app and not want_runtime and kind != "app":
            continue
        if want_runtime and not want_app and kind != "runtime":
            continue
        if columns == ["application", "branch"]:
            # Flatpak 1.18 with FLATPAK_FANCY_OUTPUT=0 (or stdout not a TTY):
            # no header, cells joined by "\t", last cell unpadded
            # (app/flatpak-table-printer.c, flatpak_table_printer_print_full()).
            rows.append(f"{ref_id}\t{branch}")
        elif columns == ["application"]:
            rows.append(ref_id)
        else:
            rows.append(raw)
    return rows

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
    offline_remotes = set(state.get("offline_remotes", []))
    remote_refs = state.get("remote_refs", {})
    # flatpak never reinstalls refs listed in xa.preinstalled; skip_install
    # models refs flatpak skipped for another reason (e.g. one remote failing).
    skipped = set(state.get("skip_install", [])) | set(read_preinstalled())
    newly = []
    for ref in to_install:
        if ref in skipped:
            continue
        # If remote_refs maps remotes, only install refs on online remotes.
        hosts = [r for r, refs in remote_refs.items() if ref in refs]
        if hosts and all(r in offline_remotes for r in hosts):
            continue
        if ref not in installed:
            installed.append(ref)
        newly.append(ref)
    record_preinstalled(newly)
    state["installed"] = installed
    state_path.write_text(json.dumps(state), encoding="utf-8")
    sys.exit(0)

if cmd == "list":
    if "list_stdout_override" in state:
        sys.stdout.write(state["list_stdout_override"])
        sys.exit(state.get("list_exit", 0))
    for line in format_rows(state.get("installed", []), args):
        print(line)
    sys.exit(0)

if cmd == "remotes":
    if "remotes_stdout_override" in state:
        sys.stdout.write(state["remotes_stdout_override"])
        sys.exit(state.get("remotes_exit", 0))
    for remote in state.get("remotes", []):
        print(remote)
    sys.exit(0)

if cmd == "remote-ls":
    remote = args[-1] if args else ""
    if not state.get("online", False) or remote in set(state.get("offline_remotes", [])):
        print(f"error: Unable to load summary from remote {remote}: Network is unreachable", file=sys.stderr)
        sys.exit(1)
    override = state.get("remote_ls_stdout_override", {})
    if remote in override:
        sys.stdout.write(override[remote])
        sys.exit(0)
    for line in format_rows(state.get("remote_refs", {}).get(remote, []), args):
        print(line)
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

        repo_config = temp / "var/lib/flatpak/repo/config"
        repo_config.parent.mkdir(parents=True, exist_ok=True)
        preinstalled = flatpak_state.get("preinstalled", [])
        repo_config.write_text(
            "[core]\nrepo_version=1\nmode=bare-user-only\n"
            + (f"xa.preinstalled={';'.join(preinstalled)}\n" if preinstalled else ""),
            encoding="utf-8",
        )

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
            "OHIO_FLATPAK_REPO_CONFIG": str(repo_config),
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
        self.assertIn(("StartLimitIntervalSec", "600"), unit_entries)
        self.assertIn(("StartLimitBurst", "3"), unit_entries)
        svc_entries = sections.get("Service", [])
        self.assertIn(("RemainAfterExit", "yes"), svc_entries)
        self.assertIn(("Restart", "on-failure"), svc_entries)
        self.assertIn(("RestartSec", "30"), svc_entries)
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
        daemon_src = DAEMON_PY.read_text(encoding="utf-8")
        fn = daemon_src[daemon_src.index("def start_flatpak_preinstall("):daemon_src.index("def end_users(")]
        self.assertIn("/usr/libexec/ohio-flatpak-preinstall", fn)
        self.assertNotIn("gives up without", fn)

        live_doc = LIVE_ISO_DOC.read_text(encoding="utf-8")
        self.assertIn("/usr/libexec/ohio-flatpak-preinstall", live_doc)
        self.assertIn("3 times at 30 s", live_doc)

        # Load daemon.py with minimal stubs for D-Bus/GLib/local helpers and
        # exercise both the wrapper path and the os.access fallback path.
        fake_dbus = types.ModuleType("dbus")
        fake_dbus.DBusException = Exception
        fake_dbus_service = types.ModuleType("dbus.service")
        fake_dbus_service.Object = object
        fake_dbus_service.signal = lambda *a, **kw: (lambda f: f)
        fake_dbus_service.method = lambda *a, **kw: (lambda f: f)
        fake_dbus_mainloop = types.ModuleType("dbus.mainloop")
        fake_dbus_mainloop_glib = types.ModuleType("dbus.mainloop.glib")
        fake_dbus_mainloop.glib = fake_dbus_mainloop_glib
        fake_dbus.service = fake_dbus_service
        fake_dbus.mainloop = fake_dbus_mainloop
        fake_gi = types.ModuleType("gi")
        fake_gi_repo = types.ModuleType("gi.repository")
        fake_gi_repo.GLib = mock.MagicMock()
        fake_gi.repository = fake_gi_repo

        stubs = {
            "dbus": fake_dbus,
            "dbus.service": fake_dbus_service,
            "dbus.mainloop": fake_dbus_mainloop,
            "dbus.mainloop.glib": fake_dbus_mainloop_glib,
            "gi": fake_gi,
            "gi.repository": fake_gi_repo,
            "disks": types.ModuleType("disks"),
            "origin": types.ModuleType("origin"),
            "strength": types.ModuleType("strength"),
        }
        prev = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        writes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            spec = importlib.util.spec_from_file_location("ohio_installer_daemon_test", DAEMON_PY)
            daemon = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(daemon)
        finally:
            sys.dont_write_bytecode = writes
            for k, old in prev.items():
                if old is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = old

        for wrapper_executable, expected_cmd in (
            (True, ["/usr/libexec/ohio-flatpak-preinstall"]),
            (False, ["/usr/bin/flatpak", "preinstall", "-y"]),
        ):
            recorded: list[tuple[str, ...]] = []

            def fake_quiet(*args):
                recorded.append(args)
                return subprocess.CompletedProcess(args, 0, "", "")

            with mock.patch.object(daemon, "quiet", side_effect=fake_quiet), \
                 mock.patch.object(daemon.os, "unlink", side_effect=FileNotFoundError), \
                 mock.patch.object(daemon.os, "access", return_value=wrapper_executable) as mock_access:
                daemon.start_flatpak_preinstall()

            mock_access.assert_called_once_with("/usr/libexec/ohio-flatpak-preinstall", os.X_OK)
            self.assertEqual(len(recorded), 2)
            self.assertEqual(recorded[0], ("flatpak", "preinstall", "--help"))
            systemd_run_args = recorded[1]
            self.assertEqual(systemd_run_args[0], "systemd-run")
            self.assertIn("--unit=dakota-flatpak-preinstall", systemd_run_args)
            self.assertIn("Restart=on-failure", systemd_run_args)
            self.assertIn("RestartSec=30", systemd_run_args)
            self.assertIn("StartLimitIntervalSec=600", systemd_run_args)
            self.assertIn("StartLimitBurst=3", systemd_run_args)
            self.assertEqual(list(systemd_run_args[-len(expected_cmd):]), expected_cmd)

        ui = INSTALLER_UI_PY.read_text(encoding="utf-8")
        self.assertIn("def apps_state():", ui)
        for state in ("'installing'", "'done'", "'failed'"):
            self.assertIn(state, ui)

    def test_upgrade_without_state_file_respects_flatpak_preinstalled_record(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]
        remotes = {"flathub": core_refs[:2], "flatpark": core_refs[2:]}

        # A system that ran the stock preinstall unit before this wrapper
        # existed has no state file, but flatpak recorded every ref in
        # xa.preinstalled. Removals of any of them, up to all of them, stay
        # removed and the unit stays green.
        for installed in (core_refs[1:], []):
            with tempfile.TemporaryDirectory() as d:
                env, fp_state, _, _, _, _ = self._setup_env(
                    Path(d),
                    {
                        "online": True,
                        "preinstalled": [r for r in core_refs],
                        "installed": installed,
                        "install_on_online": core_refs,
                        "remotes": ["flathub", "flatpark"],
                        "remote_refs": remotes,
                    },
                )
                r1 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
                self.assertEqual(r1.returncode, 0, f"installed={installed}: {r1.stdout}{r1.stderr}")
                state_data = json.loads(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).read_text(encoding="utf-8"))
                self.assertIn("app/org.mozilla.firefox/stable", state_data["completed"])
                self.assertEqual(json.loads(fp_state.read_text(encoding="utf-8"))["installed"], installed)

                fp = json.loads(fp_state.read_text(encoding="utf-8"))
                fp["online"] = False
                fp_state.write_text(json.dumps(fp), encoding="utf-8")
                r2 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
                self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

    def test_unfinished_first_run_keeps_failing_until_refs_install(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            # Online, but flatpak installs only Firefox and skips Bazaar and
            # Blueshell (they are published). Run 1 fails. Run 2, as started by
            # Restart=on-failure, finds Firefox installed and recorded but no
            # state file. It must not read that as a pre-wrapper removal.
            env, fp_state, _, _, _, _ = self._setup_env(
                Path(d),
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": core_refs,
                    "skip_install": core_refs[1:],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {"flathub": core_refs[:2], "flatpark": core_refs[2:]},
                },
            )
            for attempt in (1, 2):
                r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
                self.assertEqual(r.returncode, 1, f"run {attempt}: {r.stdout}{r.stderr}")
                self.assertIn("io.github.kolunmi.Bazaar", r.stderr)
                self.assertIn("org.tunaos.blueshell", r.stderr)
                self.assertFalse(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).exists())
            self.assertEqual(json.loads(fp_state.read_text(encoding="utf-8"))["installed"], core_refs[:1])

            # The skipped refs install once flatpak stops skipping them.
            fp = json.loads(fp_state.read_text(encoding="utf-8"))
            fp["skip_install"] = []
            fp_state.write_text(json.dumps(fp), encoding="utf-8")
            r3 = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)
            self.assertEqual(set(json.loads(fp_state.read_text(encoding="utf-8"))["installed"]), set(core_refs))

    def test_nothing_installed_nothing_recorded_fails_online(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            # Fresh system, flatpak exits 0 without installing or recording
            # anything while all refs are published: not a user removal.
            env, _, _, _, _, _ = self._setup_env(
                Path(d),
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": [],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {"flathub": core_refs[:2], "flatpark": core_refs[2:]},
                },
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertFalse(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).exists())

    def test_malformed_xa_preinstalled_fails_nonzero(self) -> None:
        wrapper = self._real_execstart_target()
        with tempfile.TemporaryDirectory() as d:
            env, _, _, _, _, _ = self._setup_env(
                Path(d),
                {"online": True, "installed": [], "preinstalled": ["not-a-ref"], "remotes": ["flathub"]},
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("xa.preinstalled", r.stderr)

    def test_parsers_accept_flatpak_1_18_plain_output(self) -> None:
        """Literal bytes of `flatpak ... --columns=... ` with FLATPAK_FANCY_OUTPUT=0.

        Flatpak 1.18 (app/flatpak-table-printer.c) prints no header and joins
        cells with a single tab. `list` and `remote-ls` build the `application`
        and `branch` cells from the ref (app/flatpak-builtins-list.c,
        app/flatpak-builtins-remote-ls.c). `remotes --columns=name` prints one
        name per line (app/flatpak-builtins-remote-list.c).
        """
        loader = importlib.machinery.SourceFileLoader("ohio_flatpak_preinstall_wrapper", str(PREINSTALL_WRAPPER))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        wrapper = importlib.util.module_from_spec(spec)
        writes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        sys.modules[loader.name] = wrapper  # dataclasses looks the module up
        try:
            loader.exec_module(wrapper)
        finally:
            sys.dont_write_bytecode = writes
            sys.modules.pop(loader.name, None)

        listing = "org.mozilla.firefox\tstable\nio.github.kolunmi.Bazaar\tstable\n"
        self.assertEqual(
            wrapper.parse_app_branch_lines(listing, is_runtime=False),
            {(False, "org.mozilla.firefox", "stable"), (False, "io.github.kolunmi.Bazaar", "stable")},
        )
        self.assertEqual(
            wrapper.parse_app_branch_lines("org.freedesktop.Platform\t24.08\n", is_runtime=True),
            {(True, "org.freedesktop.Platform", "24.08")},
        )
        self.assertEqual(wrapper.parse_app_branch_lines("", is_runtime=False), set())
        self.assertEqual(wrapper.parse_remote_names("flathub\nflatpark\n"), ["flathub", "flatpark"])
        for bad in ("Application ID\tBranch\n", "org.mozilla.firefox\n", "a\tb\tc\n"):
            with self.assertRaises(ValueError, msg=bad):
                wrapper.parse_app_branch_lines(bad, is_runtime=False)

        config = (
            "[core]\nrepo_version=1\nmode=bare-user-only\n"
            "xa.preinstalled=app/io.github.kolunmi.Bazaar/x86_64/stable;"
            "runtime/org.freedesktop.Platform/x86_64/24.08\n"
        )
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config"
            self.assertEqual(wrapper.load_preinstalled_refs(cfg), set())
            cfg.write_text(config, encoding="utf-8")
            self.assertEqual(
                wrapper.load_preinstalled_refs(cfg),
                {
                    (False, "io.github.kolunmi.Bazaar", "stable"),
                    (True, "org.freedesktop.Platform", "24.08"),
                },
            )

    def test_unreachable_unrelated_remote_does_not_fail_resolved_run(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            # User removal of Firefox (recorded by flatpak in xa.preinstalled,
            # available on reachable flathub) while an unrelated user remote is
            # unreachable.
            env, fp_state, _, _, _, _ = self._setup_env(
                temp,
                {
                    "online": True,
                    "preinstalled": core_refs,
                    "installed": core_refs[1:],
                    "install_on_online": [],
                    "remotes": ["stale-remote", "flathub", "flatpark"],
                    "offline_remotes": ["stale-remote"],
                    "remote_refs": {
                        "flathub": core_refs[:2],
                        "flatpark": core_refs[2:],
                    },
                },
            )
            r_ok = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            # Fresh boot where flatpark is unreachable and Blueshell is unresolved
            # must still fail non-zero.
            env, _, _, _, _, _ = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": core_refs,
                    "remotes": ["flathub", "flatpark"],
                    "offline_remotes": ["flatpark"],
                    "remote_refs": {
                        "flathub": core_refs[:2],
                        "flatpark": core_refs[2:],
                    },
                },
            )
            r_fail = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertNotEqual(r_fail.returncode, 0, r_fail.stdout + r_fail.stderr)

    def test_unparseable_non_empty_listing_fails_nonzero(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]

        for bad_state in (
            {"online": True, "list_stdout_override": "unexpected single column\n", "remotes": ["flathub"], "remote_refs": {"flathub": core_refs}},
            {"online": True, "installed": [], "remotes": ["flathub"], "remote_ls_stdout_override": {"flathub": "unparseable-output\n"}},
            {"online": True, "installed": [], "remotes_stdout_override": "unexpected remote header\n"},
        ):
            with tempfile.TemporaryDirectory() as d:
                env, _, _, _, _, _ = self._setup_env(Path(d), bad_state)
                r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
                self.assertNotEqual(r.returncode, 0, f"expected failure for {bad_state}: {r.stdout}{r.stderr}")
                self.assertFalse(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).exists())

    def test_dispatcher_activating_and_auto_restart_branches(self) -> None:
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
            # In-flight activation (SubState=start) must not be interrupted.
            sc_state.write_text(
                json.dumps(
                    {
                        "units": {
                            "flatpak-preinstall.service": {
                                "LoadState": "loaded",
                                "ActiveState": "activating",
                                "SubState": "start",
                                "Result": "success",
                                "ExecMainStartTimestampMonotonic": "1",
                                "ExecStart": [str(wrapper)],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            r_start = subprocess.run(
                [str(NM_DISPATCHER), "", "connectivity-change"],
                env={**env, "CONNECTIVITY_STATE": "FULL"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r_start.returncode, 0, r_start.stderr)
            calls_start = sc_calls.read_text(encoding="utf-8")
            self.assertNotIn("start ", calls_start)
            self.assertNotIn("restart ", calls_start)

            # Pending auto-restart timer (SubState=auto-restart) must trigger an
            # immediate reset-failed + restart --no-block.
            sc_calls.write_text("", encoding="utf-8")
            sc_state.write_text(
                json.dumps(
                    {
                        "units": {
                            "flatpak-preinstall.service": {
                                "LoadState": "loaded",
                                "ActiveState": "activating",
                                "SubState": "auto-restart",
                                "Result": "exit-code",
                                "ExecMainStartTimestampMonotonic": "1",
                                "ExecStart": [str(wrapper)],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            r_restart = subprocess.run(
                [str(NM_DISPATCHER), "", "connectivity-change"],
                env={**env, "CONNECTIVITY_STATE": "FULL"},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertEqual(r_restart.returncode, 0, r_restart.stderr)
            calls_restart = sc_calls.read_text(encoding="utf-8")
            self.assertIn("reset-failed flatpak-preinstall.service", calls_restart)
            self.assertIn("restart --no-block flatpak-preinstall.service", calls_restart)
            self.assertEqual(
                set(json.loads(fp_state.read_text(encoding="utf-8"))["installed"]),
                set(core_refs),
            )

    def test_etc_override_install_false_wins_regardless_of_filename_and_runtimes(self) -> None:
        wrapper = self._real_execstart_target()
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            runtime_ref = "runtime/org.freedesktop.Platform/x86_64/24.08"
            core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]
            env, _, _, _, _, etc_pre = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": [*core_refs, runtime_ref],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [*core_refs[:2], runtime_ref],
                        "flatpark": core_refs[2:],
                    },
                },
                extra_preinstalls={
                    "org.example.MissingApp.preinstall": "[Flatpak Preinstall org.example.MissingApp]\nBranch=stable\nIsRuntime=false\n",
                    "org.freedesktop.Platform.preinstall": "[Flatpak Preinstall org.freedesktop.Platform]\nBranch=24.08\nIsRuntime=true\n",
                },
            )
            # Name sorts BEFORE org.example.MissingApp.preinstall, yet lives in /etc.
            (etc_pre / "00-disable-missing.preinstall").write_text(
                "[Flatpak Preinstall org.example.MissingApp]\nInstall=false\n",
                encoding="utf-8",
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            state_data = json.loads(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).read_text(encoding="utf-8"))
            self.assertIn("runtime/org.freedesktop.Platform/24.08", state_data["completed"])
            self.assertNotIn("app/org.example.MissingApp/stable", state_data["completed"])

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

    def test_etc_differently_named_override_changes_branch(self) -> None:
        wrapper = self._real_execstart_target()
        firefox_beta = "app/org.mozilla.firefox/x86_64/beta"
        firefox_stable = "app/org.mozilla.firefox/x86_64/stable"
        other_core = [
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, fp_state, _, _, _, etc_pre = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": [firefox_beta, *other_core],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [firefox_stable, firefox_beta, other_core[0]],
                        "flatpark": [other_core[1]],
                    },
                },
            )
            (etc_pre / "firefox-beta.preinstall").write_text(
                "[Flatpak Preinstall org.mozilla.firefox]\nBranch=beta\n",
                encoding="utf-8",
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            installed = json.loads(fp_state.read_text(encoding="utf-8"))["installed"]
            self.assertIn(firefox_beta, installed)
            self.assertNotIn(firefox_stable, installed)
            state_data = json.loads(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).read_text(encoding="utf-8"))
            self.assertIn("app/org.mozilla.firefox/beta", state_data["completed"])
            self.assertNotIn("app/org.mozilla.firefox/stable", state_data["completed"])

    def test_etc_same_named_partial_override_preserves_usr_branch(self) -> None:
        wrapper = self._real_execstart_target()
        firefox_stable = "app/org.mozilla.firefox/x86_64/stable"
        firefox_beta = "app/org.mozilla.firefox/x86_64/beta"
        other_core = [
            "app/io.github.kolunmi.Bazaar/x86_64/stable",
            "app/org.tunaos.blueshell/x86_64/stable",
        ]
        # Same filename as /usr with only CollectionID= must preserve Branch=stable.
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, _, _, _, _, etc_pre = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": [firefox_stable, *other_core],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [firefox_stable, firefox_beta, other_core[0]],
                        "flatpark": [other_core[1]],
                    },
                },
            )
            (etc_pre / "org.mozilla.firefox.preinstall").write_text(
                "[Flatpak Preinstall org.mozilla.firefox]\nCollectionID=org.flathub.Stable\n",
                encoding="utf-8",
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            state_data = json.loads(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).read_text(encoding="utf-8"))
            self.assertIn("app/org.mozilla.firefox/stable", state_data["completed"])
            self.assertNotIn("app/org.mozilla.firefox/*", state_data["completed"])

        # Only beta installed while stable is published must fail (not match '*').
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            env, _, _, _, _, etc_pre = self._setup_env(
                temp,
                {
                    "online": True,
                    "installed": [firefox_beta, *other_core],
                    "install_on_online": [],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [firefox_stable, firefox_beta, other_core[0]],
                        "flatpark": [other_core[1]],
                    },
                },
            )
            (etc_pre / "org.mozilla.firefox.preinstall").write_text(
                "[Flatpak Preinstall org.mozilla.firefox]\nCollectionID=org.flathub.Stable\n",
                encoding="utf-8",
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("org.mozilla.firefox", r.stderr)

    def test_omitted_branch_defaults_to_master(self) -> None:
        wrapper = self._real_execstart_target()
        core_refs = [f"app/{app}/x86_64/stable" for app in CORE_APPS]
        master_ref = "app/org.example.MasterApp/x86_64/master"
        stable_ref = "app/org.example.MasterApp/x86_64/stable"
        preinstall_text = "[Flatpak Preinstall org.example.MasterApp]\nIsRuntime=false\n"

        with tempfile.TemporaryDirectory() as d:
            env, _, _, _, _, _ = self._setup_env(
                Path(d),
                {
                    "online": True,
                    "installed": [],
                    "install_on_online": [*core_refs, master_ref],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [*core_refs[:2], master_ref, stable_ref],
                        "flatpark": core_refs[2:],
                    },
                },
                extra_preinstalls={"org.example.MasterApp.preinstall": preinstall_text},
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            state_data = json.loads(Path(env["OHIO_FLATPAK_PREINSTALL_STATE"]).read_text(encoding="utf-8"))
            self.assertIn("app/org.example.MasterApp/master", state_data["completed"])
            self.assertNotIn("app/org.example.MasterApp/*", state_data["completed"])

        # Installing only stable must not satisfy an omitted Branch= (which means master).
        with tempfile.TemporaryDirectory() as d:
            env, _, _, _, _, _ = self._setup_env(
                Path(d),
                {
                    "online": True,
                    "installed": [*core_refs, stable_ref],
                    "install_on_online": [],
                    "remotes": ["flathub", "flatpark"],
                    "remote_refs": {
                        "flathub": [*core_refs[:2], master_ref, stable_ref],
                        "flatpark": core_refs[2:],
                    },
                },
                extra_preinstalls={"org.example.MasterApp.preinstall": preinstall_text},
            )
            r = subprocess.run([str(wrapper)], env=env, capture_output=True, text=True, check=False, timeout=15)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("org.example.MasterApp", r.stderr)


REMOVE_INSTALLER = ROOT / "files/firstboot/bluefin-remove-installer.service"
ISO_FLATPAKS = ROOT / "ohio/src/flatpaks"


def exec_commands(path: Path, key: str, state_dir: Path) -> list[list[str]]:
    """The argv of each `key=` line, with /var/lib/ublue-os moved to state_dir."""
    text = path.read_text(encoding="utf-8").replace("\\\n", " ")
    commands = []
    for line in text.splitlines():
        if line.startswith(f"{key}=") and line != f"{key}=":
            command = line.split("=", 1)[1].lstrip("-")
            commands.append(shlex.split(command.replace("/var/lib/ublue-os", str(state_dir))))
    return commands


class FirstBootRuntimeCleanupTests(unittest.TestCase):
    """The ISO's runtimes survive until the apps that need them are installed (#630)."""

    def _run(self, temp: Path, commands: list[list[str]], uninstall_exit: int = 0) -> list[str]:
        calls = temp / "calls.log"
        calls.write_text("", encoding="utf-8")
        fake = temp / "flatpak"
        fake.write_text(
            f'#!/bin/sh\necho "$*" >> "{calls}"\n'
            f'case "$*" in *--unused*) exit {uninstall_exit} ;; esac\n',
            encoding="utf-8",
        )
        fake.chmod(0o755)
        env = {**os.environ, "PATH": f"{temp}:{os.environ['PATH']}"}
        for argv in commands:
            argv = [a.replace("/usr/bin/flatpak", "flatpak") for a in argv]
            subprocess.run(argv, env=env, check=False, timeout=15)
        return calls.read_text(encoding="utf-8").splitlines()

    def _unused_prunes(self, calls: list[str]) -> list[str]:
        return [c for c in calls if "--unused" in c]

    def test_runtimes_are_pruned_once_and_only_after_preinstall(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            state = temp / "state"
            remove = exec_commands(REMOVE_INSTALLER, "ExecStart", state)
            post = exec_commands(CLEANUP_DROPIN, "ExecStartPost", state)
            self.assertTrue(post, "no cleanup after flatpak-preinstall.service")

            calls = self._run(temp, remove)
            self.assertIn(
                "uninstall --system --noninteractive org.bootcinstaller.Installer", calls
            )
            self.assertEqual(self._unused_prunes(calls), [])

            # A failed cleanup is retried on the next successful preinstall.
            self.assertEqual(len(self._unused_prunes(self._run(temp, post, uninstall_exit=1))), 1)
            self.assertEqual(len(self._unused_prunes(self._run(temp, post))), 1)
            # Later boots leave the user's runtimes alone.
            self.assertEqual(self._unused_prunes(self._run(temp, post)), [])

    def test_cleanup_ordering_and_packaging(self) -> None:
        sections = parse_systemd_dropin(CLEANUP_DROPIN)
        self.assertIn(("After", "bluefin-remove-installer.service"), sections.get("Unit", []))
        # A cleanup failure must not fail (and restart) a successful preinstall.
        post = [v for k, v in sections.get("Service", []) if k == "ExecStartPost"]
        self.assertTrue(post and all(v.startswith("-") for v in post), post)
        self.assertIn(
            "flatpak-preinstall.service.d/unused-cleanup.conf",
            FIRSTBOOT_BST.read_text(encoding="utf-8"),
        )

    def test_iso_carries_the_app_store(self) -> None:
        self.assertIn("io.github.kolunmi.Bazaar", ISO_FLATPAKS.read_text(encoding="utf-8").split("\n"))


if __name__ == "__main__":
    unittest.main()
