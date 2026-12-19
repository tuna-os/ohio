"""valent-proof.sh diagnostics when Valent is missing after first boot.

ssh is replaced by a fake sshpass on PATH that answers the guest commands
from environment variables; sleep is stubbed so the wait loop is instant.
"""
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name("valent-proof.sh")

FAKE_SSHPASS = r'''#!/usr/bin/bash
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break;; *) shift;; esac; done
case "$*" in
    "test -f "*) exit 0 ;;
    "flatpak info "*) exit 1 ;;
    "cat "*) printf '%s' "$FAKE_PREINSTALL" ;;
    "flatpak --default-arch") echo x86_64 ;;
    "flatpak remotes "*) printf '%s' "$FAKE_REMOTES" ;;
    "flatpak remote-info --system "*)
        case " $FAKE_RESOLVES " in *" $4 "*) exit 0 ;; esac
        exit 1 ;;
    *) echo "unexpected guest command: $*" >&2; exit 99 ;;
esac
'''

DECL = "[Flatpak Preinstall ca.andyholmes.Valent]\nBranch=stable\nIsRuntime=false\n"


class ValentProof(unittest.TestCase):
    def run_proof(self, preinstall=DECL, remotes="flathub\nflatpark\n", resolves=""):
        with tempfile.TemporaryDirectory() as d:
            bindir = pathlib.Path(d)
            for name, body in (("sshpass", FAKE_SSHPASS), ("sleep", "#!/usr/bin/bash\nexit 0\n")):
                p = bindir / name
                p.write_text(body)
                p.chmod(0o755)
            env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                       FAKE_PREINSTALL=preinstall, FAKE_REMOTES=remotes,
                       FAKE_RESOLVES=resolves)
            return subprocess.run(["bash", str(SCRIPT), "22", "u", "p"],
                                  capture_output=True, text=True, env=env, timeout=60)

    def test_ref_not_published(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::Valent's declared ref app/ca.andyholmes.Valent/x86_64/stable "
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


if __name__ == "__main__":
    unittest.main()
