"""desktop-fastfetch-proof.sh opens the Blueshell Flatpak, not a native binary.

ssh is replaced by a fake sshpass on PATH that runs the guest commands here,
against stubs for flatpak, systemctl and systemd-run; the QEMU monitor and
the OCR tools are stubs too, and sleep is instant.
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from scripts.test_show_apps_icon import DOCK, DOTS, screenshot

SCRIPTS = pathlib.Path(__file__).resolve().parent
APP = "org.tunaos.blueshell"
PUBLISHED = "ghcr.io/tuna-os/ohio@sha256:" + "f" * 64

STUBS = {
    "sshpass": r'''
case " $* " in *" scp "*) echo "scp" >>"$FAKE_DIR/calls"; exit 0 ;; esac
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break ;; *) shift ;; esac; done
case "$*" in
    "test -e /usr/share/flatpak/preinstall.d/org.tunaos.blueshell.preinstall")
        [ "$FAKE_DECLARED" = 1 ]; exit ;;
    "test -e /usr/share/wayland-sessions/runa.desktop") [ -n "${FAKE_RUNA:-}" ]; exit ;;
    "cat /proc/sys/kernel/random/boot_id") grep -c '^reboot$' "$FAKE_DIR/calls"; exit 0 ;;
    "bash -s") [ -z "${FAKE_GUEST_FAILS:-}" ] || { echo "Connection reset by peer" >&2; exit 255; } ;;
esac
exec bash -c "$*"
''',
    # Installed once `flatpak info` was asked FAKE_READY_AFTER times.
    "flatpak": r'''
echo "flatpak $*" >>"$FAKE_DIR/calls"
case "$1" in
    info)
        echo >>"$FAKE_DIR/info"
        [ "$(wc -l <"$FAKE_DIR/info")" -gt "$FAKE_READY_AFTER" ] ;;
    ps) printf '%s\n' "$FAKE_RUNNING" ;;
esac
''',
    "systemctl": r'''
# The running session holds a shutdown inhibitor: only a reboot that ignores
# it happens (password-login-proof.sh).
case "$*" in reboot*)
    [ "$*" = "reboot --check-inhibitors=no" ] && [ -z "${FAKE_REBOOT_REFUSED:-}" ] ||
        { echo "Operation inhibited" >&2; exit 1; }
    echo reboot >>"$FAKE_DIR/calls" ;;
esac
[ "$*" = "--user show-environment" ] || exit 0
# After the reboot back, SSH answers before GDM has logged the user in: the
# session exports its socket from poll number FAKE_SESSION_AFTER on.
if [ -n "${FAKE_SESSION_AFTER:-}" ] && [ "$(grep -c '^reboot$' "$FAKE_DIR/calls")" -ge 2 ]; then
    echo >>"$FAKE_DIR/polls"
    [ "$(wc -l <"$FAKE_DIR/polls")" -ge "$FAKE_SESSION_AFTER" ] || exit 0
    echo "session up" >>"$FAKE_DIR/calls"
fi
printf '%s\n' WAYLAND_DISPLAY=tuna-nested-1 XDG_CURRENT_DESKTOP=Tuna:GNOME
exit 0
''',
    "systemd-run": 'printf "%s\\n" "$@" >"$FAKE_DIR/launch"\n',
    # The HMP monitor, and the QMP socket beside it that moves the pointer.
    "socat": r'''
case "${*: -1}" in *.qmp)
    [ -z "${FAKE_QMP_FAILS:-}" ] || exit 1
    sed -n '2,$s/^/qmp /p' >>"$FAKE_DIR/calls"
    echo '{"return": {}}'
    exit 0 ;;
esac
read -r verb path
echo "monitor $verb $path" >>"$FAKE_DIR/calls"
[ "$verb" = screendump ] || exit 0
# The dock highlights Show Apps once the pointer is moved.
if [ "$(grep -c '^qmp .*"abs"' "$FAKE_DIR/calls")" -ge 2 ] && [ -e "$FAKE_DIR/hovered.pgm" ]; then
    cp "$FAKE_DIR/hovered.pgm" "$path"
elif [ -e "$FAKE_DIR/boot.ppm" ] && [ -r "$FAKE_DIR/boot.ppm" ]; then
    cp "$FAKE_DIR/boot.ppm" "$path"
else
    : >"$path"
fi
''',
    # The copy remembers how it was made, for the tesseract stub.
    "convert": 'for out; do :; done; echo "$*" >"$out"\n',
    # The terminal shows from screendump number FAKE_SHOWN_AT on.
    # FAKE_DISPLAY=idle: off unless a key came right before the screendump;
    # FAKE_DISPLAY=off: no key brings it back. keyring: the login keyring's
    # prompt covers the terminal until Enter; stuck-keyring: until Escape.
    # tesseract reads nothing from that dark dialog unless the image is
    # thresholded (run 51659164810's screenshots).
    "tesseract": r'''
lit=1
case "$FAKE_DISPLAY" in
    idle) tail -n 2 "$FAKE_DIR/calls" | grep -qx "monitor sendkey ctrl" || lit=0 ;;
    off) lit=0 ;;
    keyring) key=ret ;;
    stuck-keyring) key=esc ;;
    dead-keyring) key=never ;;
    # Comes up only once the pointer moves, after the proof looked for it.
    late-keyring) ! grep -q '^qmp ' "$FAKE_DIR/calls" || key=ret ;;
    # No key closes it: only a click (run 52770073595's last frame).
    click-keyring) grep -q '^qmp .*"btn"' "$FAKE_DIR/calls" || key=never ;;
    # Locked again by the reboot back: up until an Escape after it.
    reboot-keyring)
        [ "$(grep -c '^reboot$' "$FAKE_DIR/calls")" -lt 2 ] ||
            awk '/^reboot$/ { n++ } n >= 2' "$FAKE_DIR/calls" | grep -qx "monitor sendkey esc" || key=never ;;
esac
# Where the words are, for the click on Cancel.
if [ "${*: -1}" = tsv ]; then
    printf '1\t1\t0\t0\t0\t0\t0\t0\t640\t200\t-1\t\n'
    printf '5\t1\t1\t1\t1\t1\t200\t150\t60\t20\t96\tCancel\n'
    exit 0
fi
if [ -n "${key:-}" ] && ! grep -qx "monitor sendkey $key" "$FAKE_DIR/calls"; then
    grep -qs -- -threshold "$1" &&
        printf '%s\n' "Authentication required" "access to the keyring Login, but it" "is locked"
    exit 0
fi
[ "$(grep -c "^monitor screendump .*/shot.ppm" "$FAKE_DIR/calls")" -ge "$FAKE_SHOWN_AT" ] || lit=0
[ "$lit" = 1 ] && echo "Linux 7.1 Ohio OHIO-E2E-FASTFETCH" || echo "Display output is not active."
''',
    "identify": 'echo "Geometry: stub image state"\n',
    "loginctl": 'echo "LockedHint=no"\n',
    "coredumpctl": 'echo "no coredumps"\n',
    "sudo": '[ "$1" != -n ] || shift\nFAKE_ROOT=1 exec "$@"\n',
    "journalctl": 'echo "runa-tuna: preinstall journal"\n',
    "bootc": r'''
[ -z "${FAKE_BOOTC_FAILS:-}" ] || exit 1
echo '{"status": {"booted": {"image": {"image": {"image": "ghcr.io/tuna-os/ohio:testing"}, "imageDigest": "sha256:abc"}}}}'
''',
    # Only the published payload is in a registry: the installed system's own
    # digest is of an image the ISO build squashed and never pushed.
    # The job's `sudo podman login` leaves an auth.json only root can read, and
    # skopeo does not fall back to anonymous access from one it cannot open.
    "skopeo": r'''
[ -n "${FAKE_ROOT:-}" ] || { echo "open auth.json: permission denied" >&2; exit 1; }
[ "${*: -1}" = "docker://$FAKE_PUBLISHED" ] || { echo "manifest unknown" >&2; exit 1; }
echo '{"Labels": {"org.opencontainers.image.revision": "0123abc"}}'
''',
    # A directory it may not read, or that is not there, fails a find that found things.
    "find": 'echo /usr/lib/libgallium-25.so; exit 1\n',
    "sha256sum": 'echo "0000  $1"\n',
    "gsettings": 'echo "\'Adwaita\'"\n',
    "chown": 'chmod u+r "$2"\n',
    "pgrep": r'''
[ "${*: -1}" = "${FAKE_SHELL:-}" ] || exit 1
echo "4242 ${*: -1}"
''',
    "busctl": r'''
case "$*" in
    *get-property*) echo 's "tuna"' ;;
    *SetSession*) echo "session ${*: -1}" >>"$FAKE_DIR/calls" ;;
esac
''',
    "sleep": "exit 0\n",
}


class DesktopFastfetchProof(unittest.TestCase):
    def run_proof(self, declared="1", ready_after=0, running=APP, branding=0,
                  display="on", shown_at=1, boot=screenshot(), boot_mode=0o644,
                  hovered=None, fake=None):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            bindir = root / "bin"
            bindir.mkdir()
            for name, body in STUBS.items():
                stub = bindir / name
                stub.write_text("#!/usr/bin/bash\n" + body)
                stub.chmod(0o755)
            for name in ("desktop-fastfetch-proof.sh", "fastfetch-ocr-match.sh", "keyring-prompt.sh",
                         "check_show_apps_icon.py", "show-apps-evidence.sh"):
                shutil.copy(SCRIPTS / name, root / name)
            # The frame plain-wait-boot left. A PGM, so that the checker reads
            # it without the stubbed convert. The branding proof's own frame has
            # no grid: it may be dimmed by the keyring prompt.
            if boot is not None:
                (root / "boot.ppm").write_bytes(boot)
                (root / "boot.ppm").chmod(boot_mode)
            if hovered is not None:
                (root / "hovered.pgm").write_bytes(hovered)
            (root / "desktop.pgm").write_bytes(screenshot(dots=[]))
            (root / "branding-proof.sh").write_text(
                f'cp "$FAKE_DIR/desktop.pgm" "$5/desktop-wallpaper.png"\n'
                f'echo "  FAIL: stub check" >"$5/branding-proof.log"\nexit {branding}\n')
            (root / "monitor").touch()
            (root / "payload-ref").write_text(PUBLISHED + "\n")
            env = dict(os.environ, FAKE_PUBLISHED=PUBLISHED,
                       OHIO_PAYLOAD_REF_FILE=str(root / "payload-ref"))
            env.update(PATH=f"{bindir}:{os.environ['PATH']}", FAKE_DIR=d,
                       FAKE_DECLARED=declared, FAKE_READY_AFTER=str(ready_after),
                       FAKE_RUNNING=running, FAKE_DISPLAY=display, FAKE_SHOWN_AT=str(shown_at),
                       **(fake or {}))
            result = subprocess.run(
                ["bash", str(root / "desktop-fastfetch-proof.sh"), "22", str(root / "monitor"),
                 "u", "p", str(root / "out.png"), str(root / "boot.ppm")],
                capture_output=True, text=True, env=env, cwd=d, timeout=60)
            state = root / "desktop-session-state.log"
            self.state = state.read_text() if state.exists() else None
            evidence = root / "show-apps-evidence.log"
            self.evidence = evidence.read_text() if evidence.exists() else ""
            self.hover_shot = (root / "show-apps-hover.png").exists()
            self.rest_shot = (root / "show-apps-rest.png").exists()
            launch, calls = root / "launch", root / "calls"
            self.launch = launch.read_text().splitlines() if launch.exists() else []
            self.calls = calls.read_text().splitlines() if calls.exists() else []
            return result

    def test_opens_the_flatpak_through_xdg_terminal_exec(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec", self.launch)
        self.assertIn("XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share",
                      self.launch)
        self.assertIn(f"OHIO_TERMINAL_OK terminal={APP}.desktop via=xdg-terminal-exec", r.stdout)
        self.assertNotIn("scp", self.calls)
        # Its window does not stay for the proofs that follow: the Flatpak
        # runs in a scope of its own, which stopping the unit does not reach.
        self.assertIn(f"flatpak kill {APP}", self.calls)

    def test_waits_for_the_first_boot_preinstall_with_the_session_awake(self):
        r = self.run_proof(ready_after=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec", self.launch)
        launched = self.calls.index("flatpak ps --columns=application")
        self.assertGreaterEqual(self.calls[:launched].count("monitor sendkey ctrl"), 3)

    def test_every_screendump_follows_a_key_press_that_keeps_the_display_on(self):
        r = self.run_proof(shown_at=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("read back from the desktop (attempt 3)", r.stdout)
        hmp = [c for c in self.calls if c.startswith("monitor ")]
        verbs = [c.split()[1] for c in hmp]
        dumps = [i for i, c in enumerate(hmp) if c.endswith("/shot.ppm")]
        self.assertEqual(len(dumps), 3)
        self.assertEqual([verbs[i - 1] for i in dumps], ["sendkey"] * 3)

    def test_wakes_an_idle_display_before_each_screendump(self):
        r = self.run_proof(display="idle")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("fastfetch read back from the desktop (attempt 1)", r.stdout)

    def test_display_that_stays_off_fails_with_the_session_state(self):
        r = self.run_proof(display="off")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("fastfetch output was not visible", r.stderr)
        self.assertIn("LockedHint=no", r.stderr)
        self.assertIn("no coredumps", r.stderr)

    def typed(self):
        return [c.split()[2] for c in self.calls
                if c.startswith("monitor sendkey ") and c != "monitor sendkey ctrl"]

    def test_unlocks_the_keyring_prompt_that_covers_the_terminal(self):
        # Automatic login hands PAM no password, so the login keyring is locked.
        r = self.run_proof(display="keyring")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.typed(), ["p", "ret"])
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)

    def test_cancels_a_keyring_prompt_the_password_does_not_unlock(self):
        r = self.run_proof(display="stuck-keyring")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.typed(), ["p", "ret", "esc"])
        # Both before the hovered frame, or the prompt would cover the dock in it.
        hovered = next(i for i, c in enumerate(self.calls) if c.endswith("/hover.ppm"))
        self.assertLess(self.calls.index("monitor sendkey esc"), hovered)
        self.assertNotIn("covers the hovered frame", self.evidence)

    def test_a_keyring_prompt_that_stays_up_is_named_in_the_evidence(self):
        r = self.run_proof(display="dead-keyring")
        self.assertIn("::warning::Show Apps evidence: the keyring prompt covers the hovered frame",
                      r.stdout)
        self.assertIn("warning: the keyring prompt covers the hovered frame", self.evidence)

    def test_a_keyring_prompt_that_comes_up_late_is_named_in_the_evidence(self):
        r = self.run_proof(display="late-keyring")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("warning: the keyring prompt covers the hovered frame", self.evidence)

    def test_clicks_cancel_on_a_prompt_that_no_key_closes(self):
        r = self.run_proof(display="click-keyring")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("covers the hovered frame", self.evidence)
        self.assertIn("keyring prompts dismissed before the Show Apps frames: 2", self.evidence)
        # The middle of the word Cancel.
        self.assertIn((230, 160), self.moves())
        buttons = [json.loads(c[4:])["arguments"]["events"][0]["data"]["down"]
                   for c in self.calls if c.startswith("qmp ") and '"btn"' in c]
        self.assertEqual(buttons, [True, False])

    def test_the_dismissals_are_bounded(self):
        r = self.run_proof(display="dead-keyring")
        self.assertIn("the keyring prompt is still up after 9 attempts", r.stdout)

    def test_a_runa_opt_in_image_is_photographed_in_the_runa_session(self):
        r = self.run_proof(fake={"FAKE_RUNA": "1", "FAKE_SHELL": "runa-tuna"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)
        # After the proof's verdict: into Runa, frames, back to what it was.
        steps = [c for c in self.calls
                 if c == "reboot" or c.startswith("session ") or c.startswith("flatpak ps")
                 or (c.startswith("qmp ") and '"abs"' in c)]
        steps = ["move" if c.startswith("qmp ") else c for c in steps]
        self.assertEqual(steps[:3], ["flatpak ps --columns=application", "session runa", "reboot"])
        self.assertEqual(steps[-2:], ["session tuna", "reboot"])
        self.assertIn("move", steps[3:-2])
        self.assertTrue(self.hover_shot)
        self.assertTrue(self.rest_shot)
        self.assertIn("shell: 4242 runa-tuna", self.evidence)
        self.assertIn("== Photographed session", self.evidence)
        self.assertIn("Runa session frame: OHIO_SHOW_APPS_OK", self.evidence)
        self.assertNotIn("runa-tuna is NOT running", self.evidence)

    def test_the_runa_session_does_not_change_a_failed_proof(self):
        r = self.run_proof(display="off", fake={"FAKE_RUNA": "1"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("session runa", self.calls)
        self.assertEqual(self.calls.count("reboot"), 2)
        self.assertIn("::warning::Show Apps evidence: runa-tuna is not running", r.stdout)
        self.assertIn("runa-tuna is NOT running", self.evidence)

    def test_waits_for_the_default_session_after_the_reboot_back(self):
        r = self.run_proof(fake={"FAKE_RUNA": "1", "FAKE_SESSION_AFTER": "5"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # The speech proof runs next and does not wait for a Wayland socket.
        self.assertIn("session up", self.calls)
        self.assertNotIn("default session did not come up", r.stdout)

    def test_a_default_session_that_never_comes_back_is_reported(self):
        r = self.run_proof(fake={"FAKE_RUNA": "1", "FAKE_SESSION_AFTER": "1000"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps evidence: the default session did not come up", r.stdout)

    def test_dismisses_the_keyring_prompt_of_the_reboot_back(self):
        r = self.run_proof(display="reboot-keyring", fake={"FAKE_RUNA": "1"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        last = len(self.calls) - 1 - self.calls[::-1].index("reboot")
        self.assertIn("monitor sendkey esc", self.calls[last:])

    def test_a_refused_reboot_is_named_in_the_evidence(self):
        r = self.run_proof(fake={"FAKE_RUNA": "1", "FAKE_REBOOT_REFUSED": "1"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for session in ("Runa", "default"):
            warning = (f"could not log in to the {session} session: "
                       "no new boot within 5 minutes; the reboot said: Operation inhibited")
            self.assertIn(f"::warning::Show Apps evidence: {warning}", r.stdout)
            self.assertIn(f"warning: {warning}", self.evidence)

    def test_an_image_without_the_runa_session_is_not_rebooted(self):
        r = self.run_proof(fake={"FAKE_SHELL": "tuna-shell-gtk"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("reboot", self.calls)
        self.assertFalse([c for c in self.calls if c.startswith("session ")])
        self.assertIn("shell: 4242 tuna-shell-gtk", self.evidence)
        # Not running is a fact about that image, not a failed collection.
        self.assertNotIn("could not collect", r.stdout)

    def test_failure_leaves_the_session_state_beside_the_screenshot(self):
        r = self.run_proof(display="off")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for text in ("LockedHint=no", "no coredumps", "Display output is not active.",
                     "stub image state"):
            self.assertIn(text, self.state)
        self.assertEqual(self.typed(), [])

    def test_success_leaves_no_session_state(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIsNone(self.state)

    def test_preinstall_that_never_finishes_fails_and_still_takes_the_screenshot(self):
        r = self.run_proof(ready_after=10**6)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"::error::the first-boot preinstall did not install {APP}", r.stdout)
        self.assertIn("preinstall journal", r.stdout)
        self.assertIn("/var/tmp/vte_term.py", self.launch)
        self.assertIn("fastfetch read back from the desktop", r.stdout)
        self.assertNotIn("OHIO_TERMINAL_OK", r.stdout)

    def test_another_terminal_fails(self):
        r = self.run_proof(running="org.gnome.Ptyxis")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("xdg-terminal-exec did not open Blueshell", r.stderr)
        self.assertNotIn("OHIO_TERMINAL_OK", r.stdout)

    def test_payload_without_blueshell_falls_back_without_waiting(self):
        r = self.run_proof(declared="0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::the installed payload has no Blueshell", r.stdout)
        self.assertIn("/var/tmp/vte_term.py", self.launch)
        self.assertFalse([c for c in self.calls if c.startswith("flatpak info")])

    def test_the_show_apps_grid_is_read_from_the_boot_screenshot(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OHIO_SHOW_APPS_OK nine dots", r.stdout)
        self.assertNotIn("::warning::Show Apps icon", r.stdout)

    def test_no_show_apps_grid_warns_without_failing(self):
        r = self.run_proof(boot=screenshot(dots=DOTS[:-1]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps icon: OHIO_SHOW_APPS_FAIL no 3x3 dot grid found", r.stdout)
        self.assertIn("hidden, covered or dimmed", r.stdout)

    def test_a_missing_boot_screenshot_warns_without_failing(self):
        r = self.run_proof(boot=None)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps icon: ", r.stdout)
        self.assertNotIn("no 3x3 dot grid", r.stdout)

    @unittest.skipIf(os.geteuid() == 0, "root reads any file")
    def test_a_boot_screenshot_that_belongs_to_root_is_taken_over(self):
        # In CI QEMU runs under sudo; the chown stub stands in for the takeover.
        r = self.run_proof(boot_mode=0)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OHIO_SHOW_APPS_OK nine dots", r.stdout)

    def test_the_install_test_passes_the_frame_plain_wait_boot_writes(self):
        justfile = (SCRIPTS.parent / "iso.justfile").read_text()
        call = justfile[justfile.index("./scripts/desktop-fastfetch-proof.sh"):]
        call = call[:call.index("\n    fi\n")]
        frame = "/tmp/plain-screenshot-final.ppm"
        self.assertIn(f'"{frame}"', call)
        self.assertIn(f'"{frame}"', justfile[justfile.index("\nplain-wait-boot target:"):])

    def moves(self):
        """Pixel positions the pointer was sent to on the 640x200 screen."""
        found = []
        for call in self.calls:
            if call.startswith("qmp "):
                command = json.loads(call[4:])
                if command["arguments"]["events"][0]["type"] != "abs":
                    continue
                self.assertEqual(command["execute"], "input-send-event")
                x, y = (e["data"]["value"] for e in command["arguments"]["events"])
                found.append((round(x * 639 / 32767), round(y * 199 / 32767)))
        return found

    def test_collects_the_hovered_show_apps_button_and_its_evidence(self):
        # The grid is centred on (412, 162); hovering lights the button up.
        lit = screenshot(extra=[(x, y) for x in range(380, 445) for y in range(130, 195)
                                if (x + y) % 2])
        r = self.run_proof(hovered=lit)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.hover_shot)
        # On the button beside the dots, then out of the way.
        self.assertEqual(self.moves()[-2:], [(430, 180), (638, 100)])
        for text in ("pointer landed on the button: yes", "ghcr.io/tuna-os/ohio:testing",
                     "digest of the locally prepared image: sha256:abc", f"payload: {PUBLISHED}",
                     "org.opencontainers.image.revision: 0123abc",
                     "github.com/tuna-os/ohio/blob/0123abc/elements/tuna/runa.bst",
                     "the image does not expose them", "'Adwaita'", "libgallium-25.so", "lavapipe",
                     "preinstall journal"):
            self.assertIn(text, self.evidence)
        self.assertNotIn("(failed: find)", self.evidence)
        # Before any terminal window opens.
        first_move = next(i for i, c in enumerate(self.calls) if c.startswith("qmp "))
        self.assertLess(first_move, self.calls.index("flatpak ps --columns=application"))

    def test_an_unchanged_button_is_not_reported_as_hovered(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pointer landed on the button: not confirmed", self.evidence)

    def test_without_a_grid_the_pointer_goes_to_the_end_of_the_dock(self):
        shape = [(x, y) for x in range(388, 436) for y in range(138, 186)]
        r = self.run_proof(boot=screenshot(dots=[], extra=shape, background=90, dock=DOCK))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.moves()[-2], (430, 168))

    def test_an_unknown_payload_warns_without_failing(self):
        r = self.run_proof(fake={"OHIO_PAYLOAD_REF_FILE": "/nonexistent"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps evidence: no pinned payload reference", r.stdout)
        self.assertIn("digest of the locally prepared image: sha256:abc", self.evidence)

    def test_a_failed_revision_lookup_says_why_in_the_job_log(self):
        r = self.run_proof(fake={"FAKE_PUBLISHED": "ghcr.io/other@sha256:0"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"::warning::.*no revision label read from the payload: .*manifest unknown")

    def test_an_unreachable_guest_says_why_in_the_job_log(self):
        r = self.run_proof(fake={"FAKE_GUEST_FAILS": "1"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"::warning::.*could not collect .*Connection reset by peer")

    def test_a_failing_collection_warns_without_failing(self):
        r = self.run_proof(fake={"FAKE_QMP_FAILS": "1", "FAKE_BOOTC_FAILS": "1"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps evidence", r.stdout)
        # The job log names what failed: the evidence log is only an artifact.
        self.assertRegex(r.stdout, r"could not collect .*\(failed: image metadata\)")
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)
        self.assertTrue(self.hover_shot)
        self.assertIn("'Adwaita'", self.evidence)

    def test_a_missing_collector_warns_without_failing(self):
        r = self.run_proof(fake={"OHIO_SHOW_APPS_EVIDENCE": "/nonexistent"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("::warning::Show Apps evidence", r.stdout)

    def test_the_desktop_proof_vm_has_the_tablet_and_its_qmp_socket(self):
        justfile = (SCRIPTS.parent / "iso.justfile").read_text()
        recipe = justfile[justfile.index("\nplain-test-qemu target"):]
        self.assertIn("-device usb-tablet -qmp unix:{{plain-qemu-monitor-installed}}.qmp,server,nowait",
                      recipe[:recipe.index("luks-boot-qemu-installed {{")])
        # The collector reads the published digest that iso-sd-boot recorded.
        self.assertIn('OHIO_PAYLOAD_REF_FILE="{{output_dir}}/{{target}}-payload-ref"', recipe)
        self.assertIn('> "${OUTPUT_DIR}/{{target}}-payload-ref"', justfile)

    def test_branding_failure_still_fails_at_the_end(self):
        r = self.run_proof(branding=1)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("OHIO_TERMINAL_OK", r.stdout)
        # The failed checks close the log, where a truncated CI log shows them.
        self.assertIn("FAIL: stub check", r.stderr)


if __name__ == "__main__":
    unittest.main()
