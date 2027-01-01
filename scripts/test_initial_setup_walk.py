"""initial-setup-walk.sh, the Large Text unit, and their CI wiring.

The stubbed QEMU monitor (socat) keeps a fake Initial Setup: screendump writes
a PPM header followed by the page title and what was typed, sendkey acts on it.
The stubbed convert passes that text through and the stubbed tesseract prints
it, so no image tool or VM is needed. After Setup Complete the fake goes on to
the new account's first login. A page titled "~..." lasts one screendump, one
titled "OVERVIEW..." closes only on Escape, and the keyring prompts close on the
password and Return, or only on a click on Cancel sent over the QMP socket.
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
WALK = SCRIPTS / "initial-setup-walk.sh"
PREPARE = SCRIPTS / "initial-setup-proof-prepare.sh"

MONITOR = r'''#!/usr/bin/env python3
import json, os, pathlib, sys

fake = pathlib.Path(os.environ["FAKE"])
state = json.loads((fake / "state.json").read_text())
pages = state["pages"]
if sys.argv[-1].endswith(".qmp"):
    if '"down": false' in sys.stdin.read():
        with (fake / "keys.log").open("a") as log:
            log.write(f"{pages[state['page']]}: click\n")
        state.update(page=state["page"] + 1, typed="")
        (fake / "state.json").write_text(json.dumps(state))
    sys.exit()
for line in sys.stdin.read().splitlines():
    command, arg = line.split(" ", 1)
    title = pages[state["page"]]
    if command == "screendump":
        if title.startswith("~"):
            state["page"] += 1
        if state.get("pending"):
            # Start Using was taken, but the summary stays up for a while, and
            # OCR misses its title once.
            if state["pending"] == 3:
                (fake / "miss").touch()
            state["pending"] -= 1
            if not state["pending"]:
                state.update(page=state["page"] + 1, focus=0)
        clock = state.setdefault("clock", 0)
        state["clock"] = clock + 1
        # The first line is the top bar: its clock changes all the time.
        pathlib.Path(arg).write_text(
            f"P6\n{os.environ.get('FAKE_SIZE', '1280 800')}\n255\nclock {clock}\n"
            f"Previous {title} Next\n{state['focus']} {state['typed']}\n")
        continue
    with (fake / "keys.log").open("a") as log:
        log.write(f"{title}: {arg}\n")
    if title == os.environ.get("FAKE_STUCK"):
        state["focus"] += int(os.environ.get("FAKE_REDRAWS", "0"))
        continue
    leave = "alt-s" if title in ("Network", "Connect Your Online Accounts", "AI Assistant",
                               "Al Assistant") else "alt-n"
    valid = title != "Password" or state["typed"].count("|") == 1 and len(set(state["typed"].split("|"))) == 1
    if title == "Setup Complete":
        # "Start Using" has no shortcut and is not focused.
        leave = "ret" if state["focus"] else None
        if arg == leave and os.environ.get("FAKE_SLOW_LEAVE"):
            state["pending"] = 3
            continue
        state["focus"] = int(arg == "tab")
    elif title.startswith("OVERVIEW"):
        leave = "esc"
    elif "keyring" in title:
        leave = "ret" if state["typed"] == "ohio7proof9test" and "stubborn" not in title else None
    elif "Take Tour" in title:
        leave = "esc"
    elif title.startswith("Not listed?"):
        # Return picks the user, then the password and Return sign in.
        leave = "ret" if state["typed"] == "ohio7proof9test" else None
        if arg == "ret" and not leave:
            state["typed"] = ""
    if arg == leave and valid and state["page"] + 1 < len(pages):
        state.update(page=state["page"] + 1, typed="", focus=0)
    elif arg == "alt-c" and title == "Password":
        state["focus"] = 1
        state["typed"] += "|"
    elif len(arg) == 1:
        state["typed"] += arg
(fake / "state.json").write_text(json.dumps(state))
'''

STUBS = {
    "socat": MONITOR,
    "sleep": "#!/usr/bin/bash\nexit 0\n",
    # "rgb:-" is the screen below the top bar, "png:-" the header for OCR.
    "convert": r'''#!/usr/bin/bash
case "${!#}" in
    rgb:-) tail -n +5 "$1" ;;
    png:-) sed -n 5p "$1" ;;
    *) cp "$1" "${!#}" ;;
esac
''',
    # "-" is the OCR pipe; keyring-prompt.sh names a file.
    "tesseract": r'''#!/usr/bin/bash
if [ "${!#}" = tsv ]; then
    grep -q Cancel "$1" && printf '1\t1\t0\t0\t0\t0\t0\t0\t1280\t800\t-1\t\n5\t1\t1\t1\t1\t1\t600\t500\t80\t30\t90\tCancel\n'
elif [ -e "$FAKE/miss" ]; then
    if [ "$1" = - ]; then cat >/dev/null; rm "$FAKE/miss"; fi
elif [ "$1" = - ]; then cat; else cat "$1"; fi
''',
}

SETUP = ["Welcome", "Typing", "Network", "Privacy", "Time Zone", "About You", "Password", "Setup Complete"]
FIRST_LOGIN = ["Connect Your Online Accounts", "AI Assistant", "Welcome to Ohio Take Tour", "desktop"]
PAGES = SETUP + FIRST_LOGIN
KEYRING = "Authentication required: the login keyring is locked"


class InitialSetupWalk(unittest.TestCase):
    def walk(self, pages=PAGES, **env):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = pathlib.Path(tmp.name)
        bindir = fake / "bin"
        bindir.mkdir()
        for name, body in STUBS.items():
            path = bindir / name
            path.write_text(body)
            path.chmod(0o755)
        (fake / "monitor.sock").touch()
        (fake / "monitor.sock.qmp").touch()
        self.out = fake / "out"
        (fake / "state.json").write_text(
            '{"pages": %s, "page": 0, "typed": "", "focus": 0}' % str(pages).replace("'", '"'))
        result = subprocess.run(
            ["bash", str(WALK), str(fake / "monitor.sock"), str(fake / "out"), "default"],
            env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", FAKE=str(fake), **env),
            capture_output=True, text=True, check=False, timeout=60)
        keys = (fake / "keys.log").read_text().splitlines() if (fake / "keys.log").exists() else []
        shots = sorted(p.name for p in (fake / "out").glob("*.png"))
        return result, keys, shots

    def test_screenshots_every_page(self):
        result, keys, shots = self.walk()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(shots, [
            "default-01-welcome.png", "default-02-typing.png", "default-03-network.png",
            "default-04-privacy.png", "default-05-time-zone.png",
            "default-06-about-you-filled.png", "default-06-about-you.png",
            "default-07-password-filled.png", "default-07-password.png",
            "default-08-setup-complete.png", "default-09-online-accounts.png",
            "default-10-ai-assistant.png", "default-11-welcome-tour.png",
            "default-12-first-login-done.png",
        ])
        self.assertIn("Network: alt-s", keys)
        self.assertIn("Password: alt-c", keys)
        self.assertNotIn("Password: alt-p", keys)  # also _Previous
        self.assertEqual([k for k in keys if k.startswith("Setup Complete:")],
                         ["Setup Complete: tab", "Setup Complete: ret"])

    def test_second_summary_fails(self):
        pages = SETUP + FIRST_LOGIN[:2] + ["Setup Complete", "desktop"]
        result, _, shots = self.walk(pages=pages)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Setup Complete is shown a second time", result.stderr)
        self.assertIn("default-failure.png", shots)

    def test_late_second_summary_fails(self):
        pages = SETUP + FIRST_LOGIN[:2] + ["~", "~", "~", "~", "Setup Complete", "desktop"]
        result, _, _ = self.walk(pages=pages)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Setup Complete is shown a second time", result.stderr)

    def test_second_summary_right_after_the_first_fails(self):
        # With nothing between them the two look like one that stays up.
        for between, error in (([], "Start Using did not leave Setup Complete"),
                               (["~"], "Setup Complete is shown a second time"),
                               (["~", "~"], "Setup Complete is shown a second time")):
            with self.subTest(between=between):
                result, keys, _ = self.walk(pages=SETUP + between + ["Setup Complete"] + FIRST_LOGIN)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertEqual(keys.count("Setup Complete: ret"), 1)

    def test_one_missed_read_is_not_leaving_the_summary(self):
        result, _, _ = self.walk(FAKE_SLOW_LEAVE="1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_clears_a_keyring_prompt(self):
        pages = SETUP + FIRST_LOGIN[:1] + [KEYRING] + FIRST_LOGIN[1:]
        result, keys, _ = self.walk(pages=pages)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"{KEYRING}: ret", keys)

    def test_clicks_cancel_on_a_prompt_that_stays(self):
        prompt = KEYRING + " (stubborn) Cancel"
        result, keys, _ = self.walk(pages=SETUP + FIRST_LOGIN[:1] + [prompt] + FIRST_LOGIN[1:])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"{prompt}: click", keys)

    def test_a_keyring_prompt_that_never_closes_fails(self):
        result, _, _ = self.walk(pages=SETUP + [KEYRING + " (stubborn)"] + FIRST_LOGIN)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("the keyring prompt stays up", result.stderr)

    def test_closes_an_overview_without_a_title(self):
        result, keys, _ = self.walk(pages=SETUP + ["OVERVIEW"] + FIRST_LOGIN)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OVERVIEW: esc", keys)

    def test_screenshots_the_page_and_not_the_overview_over_it(self):
        overview = "OVERVIEW " + FIRST_LOGIN[0]
        result, keys, _ = self.walk(pages=SETUP + [overview] + FIRST_LOGIN)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"{overview}: esc", keys)
        shot = (self.out / "default-09-online-accounts.png").read_text()
        self.assertIn(FIRST_LOGIN[0], shot)
        self.assertNotIn("OVERVIEW", shot)

    def test_reads_an_ai_assistant_title_with_a_misread_capital_i(self):
        # Run 53146817781: tesseract read "Al Assistant" off the AI Assistant page.
        result, _, _ = self.walk(pages=[p.replace("AI Assistant", "Al Assistant") for p in PAGES])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("default-10-ai-assistant.png", [p.name for p in self.out.iterdir()])

    def test_missing_first_login_page_fails(self):
        for page, missing in (("Connect Your Online Accounts", "online-accounts"),
                              ("AI Assistant", "ai-assistant")):
            with self.subTest(missing):
                result, _, _ = self.walk(pages=[p for p in PAGES if p != page])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"{missing} never appeared at first login", result.stderr)

    def test_stuck_first_login_page_fails(self):
        result, _, _ = self.walk(FAKE_STUCK="AI Assistant")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not leave ai-assistant", result.stderr)
        self.assertNotIn("predates", result.stderr)

    def test_names_an_image_whose_setup_has_no_shortcuts(self):
        # Tuna Setup before rune-adwaita #19 drew Next and Skip on every page.
        page = "AI Assistant Skip"
        pages = [page if p == "AI Assistant" else p for p in PAGES]
        result, _, _ = self.walk(pages=pages, FAKE_STUCK=page)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not leave ai-assistant: the page offers both Next and Skip, so this "
                      "image's Tuna Setup predates its keyboard shortcuts", result.stderr)

    def test_signs_in_at_a_login_screen(self):
        result, keys, shots = self.walk(pages=SETUP + ["Not listed?"] + FIRST_LOGIN)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("default-09-login-screen.png", shots)
        self.assertIn("Not listed?: 7", keys)

    def test_stuck_page_fails(self):
        result, _, shots = self.walk(FAKE_STUCK="Privacy")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("alt-n on the privacy page did not change the screen", result.stderr)
        self.assertIn("default-failure.png", shots)

    def test_redraw_without_leaving_the_page_fails(self):
        result, _, _ = self.walk(FAKE_STUCK="Privacy", FAKE_REDRAWS="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("alt-n did not leave the privacy page", result.stderr)

    def test_ignored_typing_fails(self):
        result, _, _ = self.walk(FAKE_STUCK="About You")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not change the screen", result.stderr)

    def test_wrong_screen_size_fails(self):
        result, _, _ = self.walk(FAKE_SIZE="1024 768")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not 1280x800", result.stderr)

    def test_unknown_page_fails(self):
        result, _, _ = self.walk(pages=["Something Else"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no known page title", result.stderr)


class LargeTextUnit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.record = pathlib.Path(tmp.name)
        bindir = self.record / "bin"
        bindir.mkdir()
        stubs = {
            "mount": 'mkdir -p "$2/state/deploy/test/etc"\n',
            "umount": 'mv "$1/state" "$RECORD/state"\n',
            "dconf": 'echo "$*" >> "$RECORD/dconf.log"\n',
        }
        for name, body in stubs.items():
            (bindir / name).write_text("#!/usr/bin/bash\n" + body)
            (bindir / name).chmod(0o755)
        self.env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", RECORD=str(self.record))
        subprocess.run(["bash", str(PREPARE), "/dev/fake"], env=self.env, check=True,
                       capture_output=True, timeout=60)
        self.etc = self.record / "state/deploy/test/etc"

    def run_unit(self, serial):
        (self.record / "serial").write_text(serial + "\n")
        script = (self.etc / "ohio-e2e/large-text.sh").read_text()
        script = script.replace("/sys/class/dmi/id/product_serial", str(self.record / "serial"))
        script = script.replace("/etc/dconf", str(self.record / "dconf"))
        subprocess.run(["bash", "-c", script], env=self.env, check=True, timeout=60)

    def test_unit_runs_before_gdm(self):
        wants = self.etc / "systemd/system/multi-user.target.wants/ohio-initial-setup-large-text.service"
        self.assertTrue(wants.is_symlink())
        unit = (self.etc / "systemd/system/ohio-initial-setup-large-text.service").read_text()
        self.assertIn("Before=gdm.service", unit)

    def test_normal_boot_keeps_default_text(self):
        self.run_unit("")
        self.assertFalse((self.record / "dconf").exists())

    def test_marked_boot_sets_large_text(self):
        self.run_unit("ohio-large-text")
        for db in ("distro", "ohio-e2e"):
            keyfile = self.record / f"dconf/db/{db}.d/99-ohio-e2e-large-text"
            self.assertIn("text-scaling-factor=1.25", keyfile.read_text())
        self.assertIn("system-db:ohio-e2e", (self.record / "dconf/profile/gnome-initial-setup").read_text())
        self.assertEqual((self.record / "dconf.log").read_text(), "update\n")

    def test_guest_gives_up_well_before_the_host(self):
        serial, slept = self.record / "ttyS0", self.record / "slept"
        script = (self.etc / "ohio-e2e/initial-setup-proof.sh").read_text()
        script = script.replace("/dev/ttyS0", str(serial))
        stubs = 'pgrep() { return 1; }; ps() { :; }; sleep() { echo "$1" >> "$RECORD/slept"; }\n'
        result = subprocess.run(["bash", "-c", stubs + script], env=self.env, check=False, timeout=60)
        self.assertEqual(result.returncode, 1)
        self.assertIn("OHIO_INITIAL_SETUP_FAIL", serial.read_text())
        host = re.search(r"^BOOT_DEADLINE = (\d+)", (ROOT / "ohio/src/luks-unlock.py").read_text(), re.M)
        # The host's clock starts with QEMU, so leave it time for the boot itself.
        self.assertLessEqual(sum(map(int, slept.read_text().split())), int(host[1]) // 2)


    def test_diagnostics_run_apart_from_the_marker(self):
        name = "ohio-initial-setup-diagnostics.service"
        self.assertTrue((self.etc / "systemd/system/multi-user.target.wants" / name).is_symlink())
        unit = (self.etc / "systemd/system" / name).read_text()
        self.assertIn("After=gdm.service", unit)
        # A oneshot would hold multi-user.target while it sleeps.
        self.assertIn("Type=simple", unit)
        proof = (self.etc / "ohio-e2e/initial-setup-proof.sh").read_text()
        self.assertNotIn("diagnostics", proof)

    def test_diagnostics_dump_is_bounded_and_reaches_serial(self):
        serial = self.record / "ttyS0"
        script = (self.etc / "ohio-e2e/initial-setup-diagnostics.sh").read_text()
        script = script.replace("/dev/ttyS0", str(serial))
        script = script.replace("/run/ohio-e2e-", f"{self.record}/")
        script = script.replace('"/proc/', '"$RECORD/proc/')
        (self.record / "proc/42").mkdir(parents=True)
        (self.record / "proc/42/environ").write_bytes(b"A=b\0")
        stubs = """
        sleep() { echo "$1" > "$RECORD/slept"; }
        setpriv() { :; }
        systemctl() { echo "broken.service loaded failed"; }
        coredumpctl() { echo "coredump of tuna-compositor"; }
        ps() { case "$*" in *uid=*) echo 977 ;; *) echo "42 gnome-initial-setup /usr/libexec/x" ;; esac; }
        pgrep() { echo 42; }
        journalctl() {
            case "$*" in
                *gdm.service*) echo "gdm says hello" ;;
                *_UID=977*) echo "session says hello" ;;
                *) for i in $(seq 1 5000); do echo "gnome-session line $i"; done ;;
            esac
        }
        """
        subprocess.run(["bash", "-c", stubs + script], env=self.env, check=True, timeout=60)
        dump = serial.read_text()
        self.assertTrue(dump.startswith("OHIO_INITIAL_SETUP_DIAG_BEGIN\n"))
        self.assertTrue(dump.endswith("OHIO_INITIAL_SETUP_DIAG_END\n"))
        for text in ("broken.service", "coredump of tuna-compositor", "gdm says hello",
                     "session says hello", "gnome-session line 5000", "42 gnome-initial-setup"):
            self.assertIn(text, dump)
        self.assertLess(len(dump.splitlines()), 800)
        self.assertTrue(60 <= int((self.record / "slept").read_text()) <= 90)

    def test_boot_logs_the_window_from_both_sides(self):
        units = self.etc / "systemd/user"
        client = (units / "gnome-initial-setup.service.d/ohio-e2e.conf").read_text()
        self.assertIn("Environment=WAYLAND_DEBUG=1\n", client)
        self.assertIn("LogRateLimitIntervalSec=0\n", client)
        compositor = (units / "tuna-initial-setup.service.d/ohio-e2e.conf").read_text()
        self.assertIn("Environment=TUNA_INTROSPECT_UNRESTRICTED=1\n", compositor)

    def test_dump_says_what_became_of_the_window(self):
        serial = self.record / "ttyS0"
        environ = self.record / "proc/42/environ"
        environ.parent.mkdir(parents=True)
        environ.write_bytes(b"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/977/bus\0")
        script = (self.etc / "ohio-e2e/initial-setup-diagnostics.sh").read_text()
        script = script.replace("/dev/ttyS0", str(serial)).replace('"/proc/', '"$RECORD/proc/')
        script = script.replace("/run/ohio-e2e-", f"{self.record}/")
        prefix = "host gnome-initial-setup[42]:"
        stubs = f"""
        sleep() {{ :; }}; systemctl() {{ :; }}; coredumpctl() {{ :; }}; pgrep() {{ echo 42; }}
        ps() {{ case "$*" in *uid=*|*gid=*) echo 977 ;; *-L*) echo "42 Sl do_poll gis-main" ;; esac; }}
        setpriv() {{ while [[ "$1" == --* ]]; do shift; done; "$@"; }}
        env() {{ shift; while [[ "$1" == *=* ]]; do echo "env $1"; shift; done; "$@"; }}
        gdbus() {{ echo "windows from $*"; }}
        journalctl() {{
            case "$*" in *gdm.service*) return ;; esac
            echo "{prefix} Starting gnome-initial-setup"
            echo "{prefix} [ 1.000]  -> xdg_surface#30.get_toplevel(new id xdg_toplevel#31)"
            echo "{prefix} [ 2.000] {{Default Queue}} xdg_toplevel@31.configure(1280, 768, array[4])"
            for i in $(seq 1 3000); do echo "{prefix} [ 3.000]  -> wl_surface#20.commit()"; done
            echo "{prefix} [ 4.000]  -> wl_surface#20.attach(wl_buffer#40, 0, 0)"
        }}
        """
        subprocess.run(["bash", "-c", stubs + script], env=self.env, check=True, timeout=60)
        dump = serial.read_text()
        for text in ("xdg_surface#30.get_toplevel", "xdg_toplevel@31.configure(1280, 768",
                     "wl_surface#20.attach(wl_buffer#40", "commits: 3000",
                     "env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/977/bus",
                     "org.gnome.Shell.Introspect.GetWindows", "42 Sl do_poll gis-main"):
            self.assertIn(text, dump)
        # The protocol log must not push the other journal lines out.
        journal = dump.split("== session of uid 977\n")[1].split("== initial setup threads")[0]
        self.assertIn("Starting gnome-initial-setup", journal)
        self.assertNotIn(".commit()", journal)
        self.assertLess(len(dump.splitlines()), 200)


class FailedProof(unittest.TestCase):
    """plain-test-qemu with the VM steps stubbed: what a failed proof prints."""

    def harness(self, proof, serial=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake = fake = pathlib.Path(tmp.name)
        just = shutil.which("just")
        stubs = {
            "sudo": 'exec "$@"\n',
            # Every sub-recipe succeeds but the wait for the installed boot,
            # which leaves a serial log and a last screendump behind.
            "just": '[[ " $* " == *" plain-wait-boot "* ]] || exit 0\n'
                    'seq -f "serial line %g" 1 500 > "$FAKE/serial.log"\n'
                    'cat "$FAKE/extra.log" >> "$FAKE/serial.log"\n'
                    'echo "black frame" > "$FAKE/snap.ppm"\nexit 1\n',
            # The guest's journal dump arrives while the host waits.
            "sleep": 'echo OHIO_INITIAL_SETUP_DIAG_END >> "$FAKE/serial.log"\n',
            "convert": 'cat > "${!#}"\n',
        }
        for name, body in stubs.items():
            (fake / name).write_text("#!/usr/bin/bash\n" + body)
            (fake / name).chmod(0o755)
        (fake / "snap.ppm").write_text("live environment frame\n")
        (fake / "extra.log").write_text("".join(f"{line}\n" for line in serial))
        env = dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}", FAKE=str(fake),
                   INITIAL_SETUP_PROOF=proof, INITIAL_SETUP_PROOF_OUT=str(fake / "out"))
        return subprocess.run(
            [just, "--justfile", str(ROOT / "iso.justfile"), "--working-directory", str(ROOT),
             f"plain-qemu-serial-installed={fake / 'serial.log'}",
             f"initial-setup-snap={fake / 'snap.ppm'}", "plain-test-qemu", "ohio"],
            env=env, capture_output=True, text=True, check=False, timeout=60)

    @unittest.skipUnless(shutil.which("just"), "just is not installed")
    def test_prints_the_serial_tail(self):
        result = self.harness("1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("serial line 500\n", result.stdout + result.stderr)
        self.assertNotIn("serial line 1\n", result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which("just"), "just is not installed")
    def test_waits_for_the_journal_dump(self):
        result = self.harness("1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("OHIO_INITIAL_SETUP_DIAG_END", (self.fake / "serial.log").read_text())

    @unittest.skipUnless(shutil.which("just"), "just is not installed")
    def test_saves_the_last_screendump(self):
        result = self.harness("1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.fake / "out/last-screendump.png").read_text(), "black frame\n")

    @unittest.skipUnless(shutil.which("just"), "just is not installed")
    def test_prints_the_markers_and_the_whole_journal_dump(self):
        dump = ["OHIO_INITIAL_SETUP_DIAG_BEGIN", *(f"journal {i}" for i in range(200))]
        result = self.harness("1", serial=["OHIO_INITIAL_SETUP_OK", *dump])
        output = result.stdout + result.stderr
        self.assertIn("OHIO_INITIAL_SETUP_OK\n", output)
        self.assertIn("journal 0\n", output)

    @unittest.skipUnless(shutil.which("just"), "just is not installed")
    def test_other_runs_print_no_tail(self):
        result = self.harness("0")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("serial line", result.stdout + result.stderr)
        self.assertFalse((self.fake / "out").exists())
        self.assertNotIn("DIAG_END", (self.fake / "serial.log").read_text())


class Wiring(unittest.TestCase):
    def test_both_initial_setup_boots_have_the_tablet_and_its_qmp_socket(self):
        # click_cancel needs them.
        harness = (ROOT / "iso.justfile").read_text()
        self.assertIn('[[ "${DESKTOP_PROOF:-0}" == 1 || "${INITIAL_SETUP_PROOF:-0}" == 1 ]]', harness)
        self.assertIn('OHIO_INSTALLED_QEMU_ARGS="$OHIO_INSTALLED_QEMU_ARGS -smbios', harness)
        self.assertIn('"{{plain-qemu-monitor-installed}}.qmp"', harness)

    def test_harness_walks_both_sizes_and_uploads_them(self):
        harness = (ROOT / "iso.justfile").read_text()
        self.assertIn("./scripts/initial-setup-walk.sh", harness)
        self.assertIn("-smbios type=1,serial=ohio-large-text", harness)
        self.assertIn("${OHIO_INSTALLED_QEMU_ARGS:-}", harness)
        workflow = (ROOT / ".github/workflows/test-plain-install.yml").read_text()
        self.assertIn("'scripts/initial-setup-walk.sh'", workflow)
        self.assertIn("path: output/initial-setup/*.png", workflow)


if __name__ == "__main__":
    unittest.main()
