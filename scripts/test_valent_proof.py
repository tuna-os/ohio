"""valent-proof.sh diagnostics, org.tunaos.valent targeting, and PR/blocking gating.

ssh is replaced by a fake sshpass on PATH that answers the guest commands
from environment variables; sleep is stubbed so the wait loop is instant.
"""
import os
import pathlib
import subprocess
import tempfile
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = pathlib.Path(__file__).with_name("valent-proof.sh")
PLAIN_WORKFLOW = ROOT / ".github/workflows/test-plain-install.yml"

FAKE_SSHPASS = r'''#!/usr/bin/bash
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break;; *) shift;; esac; done
case "$*" in
    "test -f /usr/share/flatpak/preinstall.d/org.tunaos.valent.preinstall")
        [ "${FAKE_PREINSTALL_EXISTS:-1}" = 1 ] && exit 0
        exit 1 ;;
    "test -f /usr/share/nautilus-python/extensions/valent-nautilus.py")
        [ "${FAKE_NAUTILUS_EXISTS:-1}" = 1 ] ;;
    "test -f "*) exit 0 ;;
    "flatpak info org.tunaos.valent")
        [ "${FAKE_INSTALLED:-0}" = 1 ] && exit 0
        exit 1 ;;
    "flatpak info "*) exit 1 ;;
    "cat /usr/share/flatpak/preinstall.d/org.tunaos.valent.preinstall")
        printf '%s' "$FAKE_PREINSTALL" ;;
    "flatpak --default-arch") echo x86_64 ;;
    "flatpak remotes "*) printf '%s' "$FAKE_REMOTES" ;;
    "flatpak remote-info --system "*)
        case " $FAKE_RESOLVES " in *" $4 "*) exit 0 ;; esac
        exit 1 ;;
    "bash -s")
        script=$(cat)
        case "$script" in
            *ca.andyholmes.Valent*)
                echo "guest script still references ca.andyholmes.Valent" >&2
                exit 98 ;;
        esac
        printf '%s\n' "$script" | grep -q "org.tunaos.valent" || {
            echo "guest script missing org.tunaos.valent" >&2
            exit 97
        }
        printf '%s\n' "$script" | grep -q "/org/tunaos/valent" || {
            echo "guest script missing /org/tunaos/valent" >&2
            exit 96
        }
        printf '%s\n' "$script" | grep -q "org.tunaos.valent.desktop" || {
            echo "guest script missing org.tunaos.valent.desktop" >&2
            exit 95
        }
        # Run the guest script itself, against the gsettings and gdbus stubs.
        [ -z "${FAKE_GUEST:-}" ] || exec bash -c "$script"
        echo "Valent proof: installed, extension running, service up, device model answering"
        exit 0 ;;
    *) echo "unexpected guest command: $*" >&2; exit 99 ;;
esac
'''

# FAKE_GUEST names the guest check that fails, or "ok".
FAKE_GSETTINGS = r'''#!/usr/bin/bash
[ "$FAKE_GUEST" = disabled ] || echo "['org.tuna.extensions.Valent']"
'''
FAKE_GDBUS = r'''#!/usr/bin/bash
case "$*" in
    *Extensions.List*)
        if [ -n "${FAKE_LIST:-}" ]; then printf '%s\n' "$FAKE_LIST"; exit 0; fi
        state=running; [ "$FAKE_GUEST" = not-running ] && state=failed
        valent='{"capabilities":[{"name":"add-quick-settings-toggle"}],"error":null,"id":"org.tuna.extensions.Valent",'
        valent+='"sandbox":{"dbus_talk":["org.tunaos.valent"]},"state":"'$state'"}'
        # gdbus prints GVariant text: a string holding an apostrophe (Agent
        # Quota's "agents' quota") is double-quoted, with each " escaped.
        if [ "${FAKE_APOSTROPHE:-1}" = 1 ]; then
            list='[{"description":"your agents'\'' quota","id":"org.tuna.extensions.AgentQuota","state":"off"},'"$valent]"
            printf '("%s",)\n' "${list//\"/\\\"}"
        else
            printf "('%s',)\n" "[$valent]"
        fi ;;
    *Application.Activate*)
        [ "$FAKE_GUEST" != activate ] || exit 1
        [ -z "${FAKE_STATE:-}" ] || { echo activate >>"$FAKE_STATE/calls"; rm -f "$FAKE_STATE/gone"; } ;;
    *NameHasOwner*)
        if [ "$FAKE_GUEST" = not-started ] || [ -e "${FAKE_STATE:-/nonexistent}/gone" ]; then
            echo "(false,)"
        else
            echo "(true,)"
        fi ;;
    *GetManagedObjects*)
        [ "$FAKE_GUEST" != no-model ] || exit 1
        [ -n "${FAKE_STATE:-}" ] || exit 0
        echo model >>"$FAKE_STATE/calls"
        # The first FAKE_DROPS calls get no reply: Valent leaves the bus.
        if [ "$(grep -c model "$FAKE_STATE/calls")" -le "${FAKE_DROPS:-0}" ]; then
            : >"$FAKE_STATE/gone"
            exit 1
        fi ;;
    *) exit 99 ;;
esac
'''

FAKE_JOURNALCTL = r'''#!/usr/bin/bash
[ "${FAKE_JOURNAL_FAILS:-0}" != 1 ] || exit 1
if [[ " $* " == *" --user "* ]]; then
    lines=; for arg; do case "$arg" in --lines=*) lines=${arg#--lines=} ;; esac; done
    exec > >(tail -n "${lines:-+1}")
    echo "host valent[1]: Valent crashed here"
    echo "host other[2]: GLib-CRITICAL unrelated line"
    for i in $(seq 1 400); do echo "host filler: $i"; done
    echo "host dbus-daemon[3]: newest user line"
else
    echo "host systemd-coredump[4]: Process 1 dumped core"
    echo "host kernel: Out of memory: Killed process 5"
    echo "host kernel: xdp[6]: segfault at 0"
    echo "host NetworkManager[7]: unrelated system line"
fi
'''

# The stack frames do not name Valent, so a grep for it would drop them. The
# dump may be recorded under another name, so info takes no match.
FAKE_COREDUMPCTL = r'''#!/usr/bin/bash
[ "${FAKE_NO_COREDUMP:-0}" != 1 ] || { echo "No coredumps found." >&2; exit 1; }
[ -e "$FAKE_STATE/slept" ] || { echo "No coredumps found." >&2; exit 1; }
case "$*" in
    *list*) echo "TIME PID SIG EXE /app/bin/listed-dump" ;;
    "-1 --no-pager info")
        echo "Signal: 11 (SEGV)"
        echo "#0  0x0000 g_variant_new_string (libglib-2.0.so.0)" ;;
    *) exit 99 ;;
esac
'''
FAKE_FLATPAK = r'''#!/usr/bin/bash
[ "$*" = "info org.tunaos.valent" ] || exit 99
[ "${FAKE_FLATPAK_FAILS:-0}" != 1 ] || exit 1
echo "Commit: 0123abcd"
'''
# The guest's sudo is only passwordless in some proofs.
FAKE_SUDO = r'''#!/usr/bin/bash
[ "${FAKE_SUDO_DENIED:-0}" != 1 ] || { echo "sudo: a password is required" >&2; exit 1; }
[ "$1" != -n ] || shift
exec "$@"
'''
# systemd-coredump needs a moment: the dump shows up only after a wait.
FAKE_SLEEP = r'''#!/usr/bin/bash
[ -z "${FAKE_STATE:-}" ] || : >"$FAKE_STATE/slept"
'''

DECL = "[Flatpak Preinstall org.tunaos.valent]\nBranch=stable\nIsRuntime=false\n"


class ValentProof(unittest.TestCase):
    def run_proof(self, preinstall=DECL, remotes="flathub\nflatpark\n", resolves="",
                  preinstall_exists="1", installed="0", extra_env=None):
        with tempfile.TemporaryDirectory() as d:
            bindir = pathlib.Path(d)
            for name, body in (("sshpass", FAKE_SSHPASS), ("sleep", FAKE_SLEEP),
                               ("coredumpctl", FAKE_COREDUMPCTL), ("sudo", FAKE_SUDO),
                               ("gsettings", FAKE_GSETTINGS), ("gdbus", FAKE_GDBUS),
                               ("journalctl", FAKE_JOURNALCTL),
                               ("flatpak", FAKE_FLATPAK)):
                p = bindir / name
                p.write_text(body)
                p.chmod(0o755)
            env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                       FAKE_PREINSTALL=preinstall, FAKE_REMOTES=remotes,
                       FAKE_RESOLVES=resolves,
                       FAKE_PREINSTALL_EXISTS=preinstall_exists,
                       FAKE_INSTALLED=installed)
            if extra_env:
                env.update(extra_env)
            else:
                env.pop("OHIO_VALENT_PROOF", None)
            return subprocess.run(["bash", str(SCRIPT), "22", "u", "p"],
                                  capture_output=True, text=True, env=env, timeout=60)

    def test_ref_not_published(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::Valent's declared ref app/org.tunaos.valent/x86_64/stable "
                      "is not published on any configured remote (flathub, flatpark); "
                      "first-boot preinstall skipped it", r.stdout)

    def test_ref_resolves_but_not_installed(self):
        r = self.run_proof(resolves="flatpark")
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::Valent's ref resolves on flatpark but is not installed after first boot",
                      r.stdout)

    def test_unparseable_preinstall(self):
        r = self.run_proof(preinstall="garbage\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::Could not parse Valent's app ID or Branch", r.stdout)

    def test_no_remotes(self):
        r = self.run_proof(remotes="")
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not published on any configured remote (none)", r.stdout)

    def test_missing_preinstall_required_fails(self):
        r = self.run_proof(preinstall_exists="0")
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::Valent's preinstall declaration is missing", r.stdout)

    def test_missing_nautilus_extension_fails(self):
        r = self.run_proof(extra_env={"FAKE_NAUTILUS_EXISTS": "0"})
        self.assertEqual(r.returncode, 1)
        self.assertIn('::error::Files "Send to Device" (valent-nautilus.py) is missing', r.stdout)

    def test_guest_failures_are_annotated(self):
        for fake, message in (
                ("disabled", "Valent's extension is not enabled by default"),
                ("not-running", "the shell is not running Valent's extension: "),
                ("activate", "Valent's Activate call failed"),
                ("not-started", "Valent did not start"),
                ("no-model", "Valent's device model did not answer")):
            with self.subTest(fake):
                r = self.run_proof(installed="1", extra_env={"FAKE_GUEST": fake})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                errors = [line for line in r.stdout.splitlines() if line.startswith("::error::")]
                self.assertEqual(len(errors), 1, r.stdout)
                self.assertTrue(errors[0].startswith("::error::" + message), errors[0])

    def test_guest_passes(self):
        r = self.run_proof(installed="1", extra_env={"FAKE_GUEST": "ok"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("::error::", r.stdout)

    def run_drops(self, drops, **env):
        with tempfile.TemporaryDirectory() as state:
            r = self.run_proof(installed="1", extra_env={
                "FAKE_GUEST": "ok", "FAKE_STATE": state, "FAKE_DROPS": str(drops), **env})
            return r, (pathlib.Path(state) / "calls").read_text().split()

    def test_dropped_model_call_is_retried_and_warned(self):
        for drops in (1, 2):
            with self.subTest(drops=drops):
                r, calls = self.run_drops(drops)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertNotIn("::error::", r.stdout)
                self.assertIn("::warning::Valent dropped the first call", r.stdout)
                # Unfiltered: criticals and frames do not name Valent.
                self.assertEqual(r.stdout.count("newest user line"), drops)
                # Valent left the bus, so each retry activates it again first.
                self.assertEqual(calls, ["activate", "model"] * (drops + 1))

    def test_model_call_gives_up_after_three_attempts(self):
        r, calls = self.run_drops(3)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("::error::Valent's device model did not answer", r.stdout)
        self.assertNotIn("Valent dropped the first call", r.stdout)
        self.assertEqual(calls.count("model"), 3)
        self.assertEqual(r.stdout.count("newest user line"), 3)

    def test_dropped_model_call_prints_the_unfiltered_journal_tail(self):
        r, _ = self.run_drops(1)
        self.assertIn("host filler: 102\n", r.stdout)
        self.assertIn("newest user line", r.stdout)
        # Bounded: lines older than the last 300 are left out.
        self.assertNotIn("host filler: 101\n", r.stdout)

    def test_dropped_model_call_prints_system_crash_lines_and_commit(self):
        for denied in ("0", "1"):
            with self.subTest(sudo_denied=denied):
                r, _ = self.run_drops(1, FAKE_SUDO_DENIED=denied)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                for line in ("dumped core", "Out of memory", "segfault at 0",
                             "/app/bin/listed-dump", "Commit: 0123abcd"):
                    self.assertIn(line, r.stdout)
                self.assertNotIn("unrelated system line", r.stdout)

    def test_unreadable_journal_does_not_fail_the_retry(self):
        r, _ = self.run_drops(1, FAKE_JOURNAL_FAILS="1", FAKE_FLATPAK_FAILS="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_dropped_model_call_prints_valents_backtrace(self):
        for denied in ("0", "1"):
            with self.subTest(sudo_denied=denied):
                r, _ = self.run_drops(1, FAKE_SUDO_DENIED=denied)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("Signal: 11 (SEGV)", r.stdout)
                self.assertIn("g_variant_new_string", r.stdout)

    def test_missing_coredump_is_reported_and_not_fatal(self):
        r, _ = self.run_drops(1, FAKE_NO_COREDUMP="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("No coredumps found.", r.stdout)

    def test_answering_model_is_not_warned(self):
        r, calls = self.run_drops(0)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Valent dropped", r.stdout)
        self.assertEqual(calls, ["activate", "model"])

    def test_running_extension_is_read_from_either_gvariant_quoting(self):
        for apostrophe in ("1", "0"):
            with self.subTest(apostrophe=apostrophe):
                r = self.run_proof(installed="1", extra_env={"FAKE_GUEST": "ok",
                                                             "FAKE_APOSTROPHE": apostrophe})
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_not_running_reports_valents_state(self):
        # The whole list is longer than a GitHub annotation keeps.
        r = self.run_proof(installed="1", extra_env={"FAKE_GUEST": "not-running"})
        self.assertIn("::error::the shell is not running Valent's extension: state=failed error=None",
                      r.stdout)

    def test_escaped_gdbus_reply(self):
        # An apostrophe in any description makes gdbus quote the whole reply
        # with double quotes and escape every inner quote.
        for state, code in (("running", 0), ("failed", 1)):
            with self.subTest(state):
                reply = (r'''("[{\"id\":\"org.tuna.extensions.AgentQuota\",'''
                         r'''\"description\":\"agents' quota\",\"state\":\"running\"},'''
                         r'''{\"id\":\"org.tuna.extensions.Valent\",'''
                         r'''\"state\":\"STATE\"}]",)''').replace("STATE", state)
                r = self.run_proof(installed="1",
                                   extra_env={"FAKE_GUEST": "ok", "FAKE_LIST": reply})
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                errors = [line for line in r.stdout.splitlines() if line.startswith("::error::")]
                self.assertEqual(len(errors), code, r.stdout)

    def test_missing_preinstall_optional_skips_for_pr(self):
        r = self.run_proof(preinstall_exists="0", extra_env={"OHIO_VALENT_PROOF": "optional"})
        self.assertEqual(r.returncode, 0)
        self.assertIn("::warning::", r.stdout)

    def test_installed_proof_targets_org_tunaos_valent(self):
        r = self.run_proof(installed="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Valent proof: installed, extension running, service up, device model answering",
                      r.stdout)

    def test_plain_install_workflow_valent_is_blocking(self):
        text = PLAIN_WORKFLOW.read_text()
        step = text.split("id: valent\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertNotIn("continue-on-error: true", step)
        self.assertIn("OHIO_VALENT_PROOF:", step)
        # A failed desktop proof must not hide the Valent diagnostics (#391).
        self.assertIn("if: ${{ !cancelled() && (steps.plain_test.outcome == 'success' "
                      "|| steps.plain_test.outcome == 'failure') }}\n", step)
        self.assertIn("PLAIN_OUTCOME: ${{ steps.plain_test.outcome }}\n", step)

    def test_plain_install_workflow_valent_skips_only_an_unreachable_failed_install(self):
        step = PLAIN_WORKFLOW.read_text().split("id: valent\n", 1)[1].split("\n      - name:", 1)[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        for outcome, reachable, proof_runs in (
                ("failure", False, False), ("failure", True, True),
                ("success", False, True), ("success", True, True)):
            with self.subTest(outcome=outcome, reachable=reachable), \
                    tempfile.TemporaryDirectory() as d:
                bindir = pathlib.Path(d)
                for name, body in (("sshpass", f"exit {0 if reachable else 255}"),
                                   ("bash", 'echo "proof $*"; echo "proof stderr" >&2; exit 7')):
                    p = bindir / name
                    p.write_text(f"#!/bin/sh\n{body}\n")
                    p.chmod(0o755)
                r = subprocess.run(
                    # GitHub's default run: shell has no pipefail.
                    ["/usr/bin/bash", "-e", "-c", script],
                    capture_output=True, text=True, timeout=60,
                    env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                             PLAIN_OUTCOME=outcome, RUNNER_TEMP=d))
                if proof_runs:
                    # The proof's own exit status fails the step.
                    self.assertEqual(r.returncode, 7, r.stdout + r.stderr)
                    self.assertIn("proof scripts/valent-proof.sh 2223 ohiotest ohiotest", r.stdout)
                    log = (bindir / "valent-proof.log").read_text()
                    self.assertIn("proof scripts/valent-proof.sh", log)
                    self.assertIn("proof stderr", log)
                else:
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertIn("::warning::Valent proof skipped", r.stdout)
                    self.assertNotIn("proof scripts/", r.stdout)

    def test_plain_install_workflow_uploads_the_valent_log(self):
        text = PLAIN_WORKFLOW.read_text()
        step = text.split("- name: Upload Valent proof log\n", 1)[1].split("\n      - name:", 1)[0]
        for line in ("if: always() && steps.valent.outcome != 'skipped'",
                     "name: plain-e2e-valent-${{ matrix.installer_channel }}"
                     "${{ steps.variant.outputs.suffix }}",
                     "path: ${{ runner.temp }}/valent-proof.log",
                     "if-no-files-found: ignore", "retention-days: 14"):
            self.assertIn(line, step)


if __name__ == "__main__":
    unittest.main()
