#!/usr/bin/env python3
"""Run first-login-proof.sh against a fake QEMU monitor and guest."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PROOF = Path(__file__).resolve().parent / "first-login-proof.sh"
WELCOME = "Welcome to Ohio Take Tour Skip"
PAGES = ["Privacy", "Connect Your Online Accounts", "AI Assistant", "Setup Complete", WELCOME, "desktop", "desktop"]
# The fake screen is the text on it: convert copies it, tesseract prints it.
STUBS = {
    "socat": 'read -r cmd arg\nn=$(cat "$FAKE/n")\ncase $cmd in\n'
             'screendump) sed -n "$((n + 1))p" "$FAKE/pages" > "$arg" ;;\n'
             'sendkey) echo $((n + 1)) > "$FAKE/n" ;;\nesac\n',
    "convert": 'if [ "${!#}" = png:- ]; then cat "$1"; else cp "$1" "${!#}"; fi\n',
    "tesseract": "cat\n",
    "sshpass": 'case "$*" in\n*default-agent*) cat "$FAKE/agent" ;;\n*accounts.conf*) echo 0 ;;\n'
               '*boot_id*) cat "$FAKE/boot" ;;\n*reboot*) echo 2 > "$FAKE/boot"; echo 6 > "$FAKE/n" ;;\nesac\n',
    "sleep": "",
}


class FirstLoginProofTests(unittest.TestCase):
    def run_proof(self, pages=PAGES, agent="''"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name)
        for name, body in STUBS.items():
            (fake / name).write_text("#!/usr/bin/bash\n" + body)
            (fake / name).chmod(0o755)
        for name, text in (("pages", "\n".join(pages)), ("n", "0"), ("boot", "1"), ("agent", agent)):
            (fake / name).write_text(text + "\n")
        (fake / "monitor").touch()
        result = subprocess.run(
            ["bash", str(PROOF), "2222", str(fake / "monitor"), "u", "p", str(fake / "out")],
            env=dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}", FAKE=str(fake)),
            capture_output=True, text=True, check=False, timeout=120)
        return result, sorted(p.name for p in (fake / "out").glob("*.png"))

    def test_records_every_page_the_welcome_and_the_next_login(self) -> None:
        result, shots = self.run_proof()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(shots, ["01-privacy.png", "02-online-accounts.png", "03-ai-assistant.png",
                                 "04-setup-complete.png", "05-welcome.png", "06-welcome-closed.png",
                                 "07-next-login.png"])

    def test_fails_when_a_page_is_offered_twice_or_never(self) -> None:
        for pages in (PAGES[:3] + PAGES[1:], PAGES[:2] + PAGES[3:]):
            self.assertNotEqual(self.run_proof(pages)[0].returncode, 0, pages)

    def test_fails_when_the_welcome_asks_about_agents(self) -> None:
        pages = [p.replace(WELCOME, WELCOME + " Set up an AI agent") for p in PAGES]
        self.assertNotEqual(self.run_proof(pages)[0].returncode, 0)

    def test_fails_when_the_welcome_returns(self) -> None:
        self.assertNotEqual(self.run_proof(PAGES[:-1] + [WELCOME])[0].returncode, 0)

    def test_fails_when_skipping_chose_an_agent(self) -> None:
        self.assertNotEqual(self.run_proof(agent="'claude'")[0].returncode, 0)


if __name__ == "__main__":
    unittest.main()
