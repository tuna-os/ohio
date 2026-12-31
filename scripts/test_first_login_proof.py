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
SETUP = ["Privacy", "Connect Your Online Accounts", "AI Assistant", "Setup Complete"]
# One line per screen, the text on it. A key press moves to the next, a "~"
# line only lasts one screendump, and a reboot goes to the line after BOOT.
PAGES = SETUP + [WELCOME, "desktop", "BOOT", "desktop"]
SHOTS = ["01-privacy.png", "02-online-accounts.png", "03-ai-assistant.png", "04-setup-complete.png",
         "05-welcome.png", "06-welcome-closed.png", "07-next-login.png"]
# $FAKE/prompt-<mode>-<line> raises the locked keyring's prompt over that line
# at the next screendump, key-<mode>-<line> at the next key press, which it
# takes. It closes on Enter (password), Escape (escape), a click (click) or
# nothing (dead).
STUBS = {
    "socat": r'''
case "${*: -1}" in *.qmp)
    if grep -q '"btn"' && [ -e "$FAKE/up" ] && [ "$(cat "$FAKE/up")" = click ]; then rm "$FAKE/up"; fi
    exit 0 ;;
esac
read -r cmd arg
n=$(cat "$FAKE/n")
raise() {
    for f in "$FAKE/$1"-*-"$n"; do
        [ -e "$f" ] || return 1
        mode=${f##*/"$1"-}; echo "${mode%-*}" > "$FAKE/up"; rm "$f"
    done
}
case $cmd in
screendump)
    raise prompt
    if [ -e "$FAKE/up" ]; then echo KEYRING > "$arg"; exit 0; fi
    line=$(sed -n "$((n + 1))p" "$FAKE/pages")
    case $line in "~"*) echo $((n + 1)) > "$FAKE/n" ;; esac
    echo "${line#\~}" > "$arg" ;;
sendkey)
    echo "$arg" >> "$FAKE/keys"
    if [ -e "$FAKE/up" ]; then
        case "$(cat "$FAKE/up") $arg" in "password ret" | "escape esc") rm "$FAKE/up" ;; esac
    elif [ "$arg" != ret ] && sed -n "$((n + 1))p" "$FAKE/pages" | grep -qF "[Enter]"; then
        :
    elif ! raise key; then
        echo $((n + 1)) > "$FAKE/n"
    fi ;;
esac
''',
    # Like tesseract, only the thresholded copy reads a dark shell dialog.
    "convert": r'''
if [[ "$*" == *-threshold* ]]; then
    sed 's/^KEYRING$/Authentication required: the keyring Login is locked/; s/^DARK //' "$1" > "${!#}"
elif [ "${!#}" = png:- ]; then
    grep -vE '^(KEYRING$|DARK )' "$1" || true
else
    cp "$1" "${!#}"
fi
''',
    "tesseract": 'if [ "${*: -1}" = tsv ]; then\n'
                 "printf '1\\t1\\t0\\t0\\t0\\t0\\t0\\t0\\t640\\t200\\t-1\\t\\n'\n"
                 "printf '5\\t1\\t1\\t1\\t1\\t1\\t200\\t150\\t60\\t20\\t96\\tCancel\\n'\n"
                 'elif [ "$1" = - ]; then cat; else cat "$1"; fi\n',
    "sshpass": r'''
case "$*" in
*"pgrep -x runa-tuna"*) [ -e "$FAKE/shell" ] ;;
*pgrep*) exit 1 ;;
*default-agent*) cat "$FAKE/agent" ;;
*accounts.conf*) echo 0 ;;
*boot_id*) cat "$FAKE/boot" ;;
*reboot*) echo 2 > "$FAKE/boot"; grep -n '^BOOT$' "$FAKE/pages" | cut -d: -f1 > "$FAKE/n" ;;
esac
''',
    "sleep": "",
}


class FirstLoginProofTests(unittest.TestCase):
    def run_proof(self, pages=PAGES, agent="''", shell=True, prompts=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name)
        for name, body in STUBS.items():
            (fake / name).write_text("#!/usr/bin/bash\n" + body)
            (fake / name).chmod(0o755)
        for name, text in (("pages", "\n".join(pages)), ("n", "0"), ("boot", "1"), ("agent", agent)):
            (fake / name).write_text(text + "\n")
        for name in ("monitor", "monitor.qmp", *prompts, *(["shell"] if shell else [])):
            (fake / name).touch()
        result = subprocess.run(
            ["bash", str(PROOF), "2222", str(fake / "monitor"), "u", "pw", str(fake / "out")],
            env=dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}", FAKE=str(fake)),
            capture_output=True, text=True, check=False, timeout=120)
        shots = {p.name: p.read_text().strip() for p in (fake / "out").glob("*.png")}
        keys = (fake / "keys").read_text().split() if (fake / "keys").exists() else []
        return result, shots, keys

    def assert_passes(self, **kwargs):
        result, shots, keys = self.run_proof(**kwargs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(shots), SHOTS)
        self.assertEqual(shots["06-welcome-closed.png"], "desktop")
        return keys

    def assert_fails(self, message, **kwargs):
        result = self.run_proof(**kwargs)[0]
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(f"FAIL: {message}", result.stderr)

    def test_records_every_page_the_welcome_and_the_next_login(self) -> None:
        self.assert_passes()

    def test_waits_out_frames_without_a_title(self) -> None:
        for at in range(1, len(SETUP) + 1):
            with self.subTest(before=PAGES[at]):
                self.assert_passes(pages=PAGES[:at] + ["~desktop", "~desktop"] + PAGES[at:])

    def test_presses_enter_where_alt_s_does_nothing(self) -> None:
        result = self.run_proof(pages=[p.replace("Setup Complete", "Setup Complete [Enter]") for p in PAGES])[0]
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_names_the_page_a_key_did_not_leave(self) -> None:
        self.assert_fails("alt-n did not leave privacy", pages=["Privacy", "desktop"])

    def test_fails_when_escape_leaves_the_welcome_up(self) -> None:
        pages = [p.replace(WELCOME, WELCOME + " [Enter]") for p in PAGES]
        self.assert_fails("Escape did not close the welcome", pages=pages)

    def test_reads_a_welcome_only_the_thresholded_copy_shows(self) -> None:
        result = self.run_proof(pages=[p.replace(WELCOME, "DARK " + WELCOME) for p in PAGES])[0]
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unlocks_the_keyring_prompt_wherever_it_covers_the_screen(self) -> None:
        for where, line in (("setup", 1), ("welcome", 4), ("next login", 7)):
            with self.subTest(where):
                keys = self.assert_passes(prompts=[f"prompt-password-{line}"])
                self.assertIn("p w ret", " ".join(keys))

    def test_sends_the_key_again_when_the_prompt_took_it(self) -> None:
        for line in (1, 4):
            with self.subTest(line=line):
                self.assert_passes(prompts=[f"key-password-{line}"])

    def test_cancels_a_prompt_the_password_does_not_close(self) -> None:
        for mode in ("escape", "click"):
            with self.subTest(mode):
                self.assert_passes(prompts=[f"prompt-{mode}-4"])

    def test_fails_when_the_prompt_stays_up(self) -> None:
        self.assert_fails("the keyring prompt stays up", prompts=["prompt-dead-1"])

    def test_fails_when_a_page_is_offered_twice(self) -> None:
        self.assert_fails("online-accounts was offered twice", pages=PAGES[:3] + PAGES[1:])

    def test_fails_when_a_page_is_never_offered(self) -> None:
        self.assert_fails("ai-assistant was never offered", pages=PAGES[:2] + PAGES[3:])

    def test_fails_when_the_welcome_asks_about_agents(self) -> None:
        pages = [p.replace(WELCOME, WELCOME + " Set up an AI agent") for p in PAGES]
        self.assert_fails("the welcome asks about accounts or agents", pages=pages)

    def test_fails_when_the_welcome_returns(self) -> None:
        for after in ([WELCOME], ["~desktop", WELCOME]):
            with self.subTest(after):
                self.assert_fails("welcome is back at the next login", pages=PAGES[:-1] + after)

    def test_fails_when_no_shell_comes_up(self) -> None:
        self.assert_fails("no desktop at the next login", shell=False)

    def test_fails_when_skipping_chose_an_agent(self) -> None:
        self.assert_fails("default-agent is 'claude'", agent="'claude'")


if __name__ == "__main__":
    unittest.main()
