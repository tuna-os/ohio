"""valent-proof.sh diagnostics, org.tunaos.valent targeting, and PR/blocking gating.

ssh is replaced by a fake sshpass on PATH that answers the guest commands
from environment variables; sleep is stubbed so the wait loop is instant.
"""
import os
import pathlib
import subprocess
import tempfile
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
        echo "Valent proof: installed, extension running, service up, device model answering"
        exit 0 ;;
    *) echo "unexpected guest command: $*" >&2; exit 99 ;;
esac
'''

DECL = "[Flatpak Preinstall org.tunaos.valent]\nBranch=stable\nIsRuntime=false\n"


class ValentProof(unittest.TestCase):
    def run_proof(self, preinstall=DECL, remotes="flathub\nflatpark\n", resolves="",
                  preinstall_exists="1", installed="0", extra_env=None):
        with tempfile.TemporaryDirectory() as d:
            bindir = pathlib.Path(d)
            for name, body in (("sshpass", FAKE_SSHPASS), ("sleep", "#!/usr/bin/bash\nexit 0\n")):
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
        self.assertIn("Valent's preinstall declaration is missing", r.stdout)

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


if __name__ == "__main__":
    unittest.main()
