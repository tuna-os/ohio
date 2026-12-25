"""branding-proof.sh's verdict: a failure names the check in an annotation.

A CI log's tail does not reach the proof's output, which is printed before the
terminal proof runs. A fake sshpass stands in for the guest.
"""
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name("branding-proof.sh")

STUBS = {
    # "test -r" finds sibling-branding.env; "bash -s" prints the guest's report.
    "sshpass": r'''
case "${!#}" in
    *"bash -s") cat >/dev/null; printf '%s\n' "$FAKE_REPORT"; exit "$FAKE_STATUS" ;;
    *) exit "${FAKE_NO_BRANDING:-0}" ;;
esac
''',
    "socat": r'''
while read -r verb path; do [ "$verb" != screendump ] || : >"$path"; done
''',
    "convert": ': >"$2"\n',
    "sleep": "exit 0\n",
}

FAILED = """  ok: accent-color = 'blue'
  FAIL: accent-color is 100% wrong
    | TUNAOS_BRANDING noise
    |   FAIL: a line quoted from a command
  FAIL: TUNAOS_BRANDING_FAIL variant=ohio desktop=gnome failed=boot.bls
OHIO_BRANDING_FAIL failures=2"""


class BrandingProofVerdict(unittest.TestCase):
    def run_proof(self, report="OHIO_BRANDING_OK", status=0, **fake):
        with tempfile.TemporaryDirectory() as d:
            tmp = pathlib.Path(d)
            bindir = tmp / "bin"
            bindir.mkdir()
            for name, body in STUBS.items():
                stub = bindir / name
                stub.write_text("#!/usr/bin/env bash\n" + body)
                stub.chmod(0o755)
            (tmp / "monitor.sock").touch()
            env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                       FAKE_REPORT=report, FAKE_STATUS=str(status), **fake)
            return subprocess.run(
                ["bash", str(SCRIPT), "22", str(tmp / "monitor.sock"), "u", "p", str(tmp / "out")],
                capture_output=True, text=True, env=env, timeout=60)

    def annotations(self, r):
        return [line for line in (r.stdout + r.stderr).splitlines() if line.startswith("::")]

    def test_failure_annotation_names_the_failed_checks(self):
        r = self.run_proof(FAILED, status=1)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.annotations(r), [
            "::error::branding proof failed: FAIL: accent-color is 100%25 wrong; "
            "FAIL: TUNAOS_BRANDING_FAIL variant=ohio desktop=gnome failed=boot.bls"])

    def test_failure_without_a_fail_line_is_still_annotated(self):
        r = self.run_proof("Connection closed by 127.0.0.1", status=255)
        self.assertEqual(r.returncode, 255, r.stdout + r.stderr)
        self.assertEqual(self.annotations(r), [
            "::error::branding proof failed: no FAIL line, see branding-proof.log"])

    def test_payload_without_branding_is_annotated_when_required(self):
        r = self.run_proof(FAKE_NO_BRANDING="1", OHIO_BRANDING_PROOF="required")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(self.annotations(r)), 1)
        self.assertIn("no-sibling-branding", self.annotations(r)[0])

    def test_success_has_no_annotation(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.annotations(r), [])

    def run_contract(self, installed, checkout, mode):
        """The guest script's boot-contract block, with a stub for each checker."""
        lines = SCRIPT.read_text().splitlines()
        start = next(i for i, line in enumerate(lines)
                     if line.startswith("if verdict=$(sudo -n /usr/libexec"))
        end = next(i for i in range(start, len(lines)) if lines[i].endswith("; fi"))
        block = "\n".join(lines[start:end + 1])
        with tempfile.TemporaryDirectory() as d:
            checker = pathlib.Path(d) / "checker"
            checker.write_text("")
            guest = f"""
fails=0
ok() {{ echo "  ok: $*"; }}
fail() {{ echo "  FAIL: $*"; fails=$((fails + 1)); }}
sudo() {{
    case "$*" in
        *libexec*) echo "{installed}"; case "{installed}" in *_OK*) return 0 ;; esac ;;
        *) echo "{checkout}"; case "{checkout}" in *_OK*) return 0 ;; esac ;;
    esac
    return 1
}}
PR_CHECKER={checker if mode == "optional" else ""}
{block}
exit "$fails"
"""
            return subprocess.run(["bash", "-c", guest], capture_output=True, text=True)

    def test_a_pull_request_accepts_the_checkouts_fix_of_the_installed_contract(self):
        r = self.run_contract("TUNAOS_BRANDING_FAIL", "TUNAOS_BRANDING_OK", "optional")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ok: TUNAOS_BRANDING_OK", r.stdout)
        self.assertIn("| TUNAOS_BRANDING_FAIL", r.stdout)

    def test_a_contract_that_fails_in_both_copies_fails(self):
        r = self.run_contract("TUNAOS_BRANDING_FAIL old", "TUNAOS_BRANDING_FAIL new", "optional")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL: TUNAOS_BRANDING_FAIL old", r.stdout)

    def test_a_required_proof_judges_only_the_installed_contract(self):
        r = self.run_contract("TUNAOS_BRANDING_FAIL", "TUNAOS_BRANDING_OK", "required")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_only_the_boot_contract_runs_as_root(self):
        # The boot loader entries on the ESP are root's to read. The guest
        # script is bash's stdin, so sudo must not read it.
        lines = [line for line in SCRIPT.read_text().splitlines()
                 if not line.lstrip().startswith("#")]
        calls = [line.strip() for line in lines if "/usr/libexec/tunaos/verify-sibling-branding" in line
                 and "files/branding/" not in line]
        self.assertEqual(calls, [
            "if verdict=$(sudo -n /usr/libexec/tunaos/verify-sibling-branding </dev/null 2>&1); "
            'then ok "$(printf \'%s\\n\' "$verdict" | tail -1)"'])
        self.assertEqual([line for line in lines if "sudo -n" in line],
                         [line for line in lines if "verdict=$(sudo" in line])
        self.assertTrue(all("</dev/null" in line for line in lines if "sudo -n" in line))


if __name__ == "__main__":
    unittest.main()
