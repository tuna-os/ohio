#!/usr/bin/env python3
"""
Automate LUKS passphrase entry for a VM booting with Plymouth.

Plymouth renders the passphrase prompt on the EFI framebuffer (not the serial
console), so we cannot detect it via serial output.  Instead we detect the
Plymouth prompt by analysing QEMU screendumps (PPM files):

  - Plymouth passphrase prompt is a static, nearly all-black screen.
  - We wait for the screendump MD5 hash to stabilise (stop changing) after
    the framebuffer has first shown any non-zero content (OVMF/boot rendered).
  - Then inject keystrokes via virsh send-key (libvirt) or QEMU HMP sendkey.

Usage:
  libvirt mode:   luks-unlock.py libvirt   <vm-name> <passphrase> <mac-address>
  qemu mode:      luks-unlock.py qemu      <monitor-sock> <passphrase> <serial-log>
                  (LUKS_PROMPT_WAIT=<seconds> leaves the prompt unanswered first)
  wait-live mode: luks-unlock.py wait-live <monitor-sock> <screenshot-path>
  wait-boot mode: luks-unlock.py wait-boot <monitor-sock> <screenshot-path> <serial-log>

Exit codes:
  0 — boot succeeded and the required display check completed
  1 — error (timed out, passphrase prompt never appeared, etc.)
  2 — passphrase sent but boot resulted in emergency shell (issue #270 reproduced)
"""

import hashlib
import os
import subprocess
import sys
import time


# ── Shared constants ──────────────────────────────────────────────────────────

POLL_INTERVAL = 3        # seconds between screenshot polls
PLYMOUTH_WAIT = 10       # seconds to wait after display goes blank before sending keys
PROMPT_DEADLINE = 300    # seconds to wait for Plymouth to take over
BOOT_DEADLINE = 300      # seconds to wait for successful boot after passphrase


# ── Libvirt helpers ───────────────────────────────────────────────────────────

def virsh_screenshot_size(vm: str, path: str) -> int:
    r = subprocess.run(["virsh", "screenshot", vm, path], capture_output=True)
    if r.returncode != 0:
        return 0
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def virsh_send_passphrase(vm: str, passphrase: str):
    key_map = {
        c: f"KEY_{c.upper()}" for c in "abcdefghijklmnopqrstuvwxyz"
    }
    key_map.update({str(i): f"KEY_{i}" for i in range(10)})
    key_map["-"] = "KEY_MINUS"
    key_map["_"] = "KEY_MINUS"
    key_map[" "] = "KEY_SPACE"

    for ch in passphrase:
        key = key_map.get(ch)
        if key is None:
            print(f"[luks-unlock] WARNING: no key mapping for {ch!r}", file=sys.stderr)
            continue
        subprocess.run(
            ["virsh", "send-key", vm, "--codeset", "linux", key],
            capture_output=True,
        )
        time.sleep(0.08)
    subprocess.run(
        ["virsh", "send-key", vm, "--codeset", "linux", "KEY_ENTER"],
        capture_output=True,
    )


def virsh_dhcp_ip(mac: str) -> str:
    r = subprocess.run(
        ["virsh", "net-dhcp-leases", "default"],
        capture_output=True, text=True,
    )
    for line in r.stdout.splitlines():
        if mac.lower() in line.lower():
            for part in line.split():
                if "/" in part and "." in part:
                    return part.split("/")[0]
    return ""


# ── QEMU monitor helpers ──────────────────────────────────────────────────────

def qemu_screendump(sock: str, path: str) -> tuple:
    """Return (brightness, md5_hash) for the screendump, or (-1, '') on error.

    PPM files are always the same byte length regardless of content, so we
    analyse pixel values rather than file size.

    brightness — average sampled pixel value (0-255).
      QEMU uninitialized: all zeros → 0.0
      OVMF/bootloader:   dim text on black → typically 0.5–5
      Plymouth prompt:   nearly all-black → typically 0.5–2, STABLE
      GDM/GNOME:         colourful UI → typically higher

    md5_hash — MD5 of the full PPM file.  Used to detect when the display
      has stopped changing (Plymouth is waiting for passphrase input).
    """
    subprocess.run(
        ["socat", "-", f"UNIX-CONNECT:{sock}"],
        input=f"screendump {path}\n".encode(),
        capture_output=True,
        timeout=5,
    )
    # Brief pause so QEMU can finish writing the PPM before we read it
    time.sleep(0.5)
    try:
        data = open(path, "rb").read()
    except OSError:
        return -1, ""
    md5 = hashlib.md5(data).hexdigest()
    # Parse PPM header: "P6\n<W> <H>\n255\n"
    try:
        header_end = data.index(b"255\n") + 4
    except ValueError:
        return -1, ""
    pixel_data = data[header_end:]
    if not pixel_data:
        return -1, ""
    # Sample every 100th byte for speed (each pixel = 3 bytes R,G,B)
    sampled = pixel_data[::100]
    return sum(sampled) / len(sampled), md5


def qemu_send_passphrase(sock: str, passphrase: str):
    # QEMU HMP sendkey takes individual key names (one per invocation).
    # Keys are sent one character at a time with a small delay.
    key_map = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
    key_map["-"] = "minus"
    key_map["_"] = "shift-minus"
    key_map[" "] = "spc"

    def _sendkey(key: str):
        subprocess.run(
            ["socat", "-", f"UNIX-CONNECT:{sock}"],
            input=f"sendkey {key}\n".encode(),
            capture_output=True,
            timeout=5,
        )

    for ch in passphrase:
        key = key_map.get(ch)
        if key is None:
            print(f"[luks-unlock] WARNING: no key mapping for {ch!r}", file=sys.stderr)
            continue
        _sendkey(key)
        time.sleep(0.1)
    _sendkey("ret")


def hold_at_prompt(serial_log: str, seconds: int):
    """Leave the passphrase prompt unanswered, as a slow person would.

    Exits 2 if the boot gives up and drops to emergency mode meanwhile.
    """
    if seconds <= 0:
        return
    print(f"[luks-unlock] Leaving the prompt unanswered for {seconds}s...", flush=True)
    deadline = time.time() + seconds
    while True:
        if qemu_check_serial(serial_log) == "emergency":
            print("[luks-unlock] ERROR: emergency mode while the passphrase prompt was waiting",
                  file=sys.stderr)
            sys.exit(2)
        remaining = deadline - time.time()
        if remaining <= 0:
            return
        time.sleep(min(POLL_INTERVAL, remaining))


def qemu_check_serial(serial_log: str) -> str:
    """Return a proof, display-manager, login, Plymouth, or emergency marker; else ''.

    Checks for systemd unit messages that appear on the serial console when the
    installed system has console=ttyS0 in its kernel cmdline.
    Falls back gracefully to '' when serial output is absent.
    """
    import re
    try:
        raw = open(serial_log, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    # Strip ANSI escape codes and collapse whitespace so that systemd status
    # lines like "  OK  ] Started \n<ESC>gdm.service\n<ESC>- GNOME Display…"
    # become searchable as a single string.
    content = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', raw)
    content_flat = ' '.join(content.split())
    if "emergency mode" in content or "emergency shell" in content:
        return "emergency"
    # The Initial Setup proof's guest unit (initial-setup-proof-prepare.sh).
    # GDM's "Started" line may never reach the serial console on that boot.
    if "OHIO_INITIAL_SETUP_OK" in content or "OHIO_INITIAL_SETUP_FAIL" in content:
        return "initial-setup-proof"
    # systemd serial output (ANSI-stripped, whitespace-collapsed):
    #   "OK ] Started gdm.service - GNOME Display Manager."
    if "Started gnome-initial-setup" in content_flat:
        return "gnome-initial-setup"
    if "Started gdm.service" in content_flat or "Started GNOME Display Manager" in content_flat:
        return "gdm"
    # SDDM, for the KDE sibling (tuna-os/tromso) this driver is shared with.
    #   "OK ] Started sddm.service - Simple Desktop Display Manager."
    if "Started sddm.service" in content_flat or "Started Simple Desktop Display Manager" in content_flat:
        return "sddm"
    # Plymouth can hide display-manager status messages even after getty starts.
    if re.search(r'(?m)^\s*\S+ login:\s*$', content):
        return "login"
    # Plymouth passphrase prompt — no ANSI codes, plain text on serial.
    if "Please enter passphrase for disk" in raw:
        return "plymouth"
    return ""



# ── Plymouth splash helpers ───────────────────────────────────────────────────
#
# With `splash`, Plymouth's theme (files/plymouth/ohio) draws Ohio's name as
# its watermark, unscaled, centred and 96% of the
# way down (two-step's WatermarkHorizontalAlignment=.5,
# WatermarkVerticalAlignment=.96). Finding those pixels in a screendump
# proves the graphical splash is up; Plymouth's text mode draws no image.
# The reference is the logo flattened onto black as a PPM, made by the
# luks-unlock-qemu recipe (OHIO_PLYMOUTH_WATERMARK).
#
# The recipe passes two references, separated by os.pathsep: a pull request
# installs the published :testing payload, which still draws the bgrt theme with
# ohio-boot-logo until this theme is published. Drop the second reference once
# :testing and :stable both carry the `ohio` theme.

WATERMARK_SEARCH = 12     # pixels either side of the expected position
WATERMARK_MAX_DIFF = 30   # mean per-channel difference over the logo's pixels


def read_ppm(path: str):
    """Return (width, height, rgb bytes) of a binary PPM, or None."""
    try:
        data = open(path, "rb").read()
    except OSError:
        return None
    fields, pos = [], 0
    while len(fields) < 4:
        while pos < len(data) and data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b"#":
            pos = data.index(b"\n", pos)
            continue
        end = pos
        while end < len(data) and not data[end:end + 1].isspace():
            end += 1
        fields.append(data[pos:end])
        pos = end
    if fields[0] != b"P6" or fields[3] != b"255":
        return None
    width, height = int(fields[1]), int(fields[2])
    pixels = data[pos + 1:pos + 1 + width * height * 3]
    return (width, height, pixels) if len(pixels) == width * height * 3 else None


def watermark_shown(screen_path: str, watermark_path: str, place=None) -> bool:
    """True when the screendump shows the watermark where two-step draws it.

    `place(sw, sh, mw, mh)` looks for another image at another position.
    """
    screen, mark = read_ppm(screen_path), read_ppm(watermark_path)
    if not screen or not mark:
        return False
    sw, sh, spx = screen
    mw, mh, mpx = mark
    if mw > sw or mh > sh:
        return False
    # The logo's own pixels: anything visibly brighter than the black it sits on.
    logo = [(x, y, mpx[(y * mw + x) * 3:(y * mw + x) * 3 + 3])
            for y in range(mh) for x in range(mw)
            if sum(mpx[(y * mw + x) * 3:(y * mw + x) * 3 + 3]) > 120]
    if not logo:
        return False
    x0, y0 = place(sw, sh, mw, mh) if place else (round(0.5 * (sw - mw)), round(0.96 * (sh - mh)))
    for dy in range(-WATERMARK_SEARCH, WATERMARK_SEARCH + 1):
        for dx in range(-WATERMARK_SEARCH, WATERMARK_SEARCH + 1):
            ox, oy = x0 + dx, y0 + dy
            if ox < 0 or oy < 0 or ox + mw > sw or oy + mh > sh:
                continue
            diff = 0
            for x, y, rgb in logo:
                i = ((oy + y) * sw + ox + x) * 3
                diff += abs(spx[i] - rgb[0]) + abs(spx[i + 1] - rgb[1]) + abs(spx[i + 2] - rgb[2])
                if diff > WATERMARK_MAX_DIFF * 3 * len(logo):
                    break
            else:
                return True
    return False


def any_watermark_shown(screen_path: str, watermarks: str) -> bool:
    """watermark_shown for any reference in an os.pathsep-separated list."""
    return any(watermark_shown(screen_path, mark) for mark in watermarks.split(os.pathsep) if mark)


LOCK_WIDTH = 44  # files/plymouth/ohio/lock.png


def entry_box_shown(screen_path: str, entry_path: str) -> bool:
    """True when the screendump shows the `ohio` theme's passphrase box.

    ohio.script draws it only while asking, after the lock, the two centred
    as one row. A plain light screen matches too, so check the watermark as well.
    """
    return watermark_shown(screen_path, entry_path, lambda sw, sh, mw, mh: (
        (sw - LOCK_WIDTH - mw) // 2 + LOCK_WIDTH, (sh - mh) // 2))


def serial_text(serial_log: str) -> str:
    import re
    try:
        raw = open(serial_log, "rb").read().decode("utf-8", "replace")
    except OSError:
        return ""
    return " ".join(re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw).split())


def kernel_cmdline(serial_log: str) -> str:
    import re
    match = re.search(r"Kernel command line: (\S.*?)(?= \[ *[0-9]+\.[0-9]+\]|$)", serial_text(serial_log))
    return match[1] if match else ""


def run_splash_check(screenshot: str, serial_log: str, watermark: str):
    """Fail unless the installed boot used `splash` and the passphrase prompt
    was Plymouth's graphical splash with Ohio's watermark."""
    cmdline = kernel_cmdline(serial_log)
    print(f"[luks-unlock] installed kernel command line: {cmdline or '(not found)'}", flush=True)
    failures = []
    if "splash" not in cmdline.split():
        failures.append("the installed kernel command line has no `splash`")
    if not any_watermark_shown(screenshot, watermark):
        failures.append(f"{screenshot} does not show Ohio's Plymouth watermark (graphical splash)")
    for failure in failures:
        print(f"[luks-unlock] ERROR: {failure}", file=sys.stderr)
    if failures:
        print(f"OHIO_PLYMOUTH_SPLASH_FAIL failures={len(failures)}", flush=True)
        sys.exit(1)
    print("OHIO_PLYMOUTH_SPLASH_OK cmdline=splash watermark=ohio prompt=luks", flush=True)

# ── Mode implementations ──────────────────────────────────────────────────────

def run_libvirt(vm: str, passphrase: str, mac: str):
    snap = "/tmp/luks-unlock-snap.png"
    seen_content = False

    print(f"[luks-unlock] libvirt mode — watching {vm} for Plymouth takeover...", flush=True)
    deadline = time.time() + PROMPT_DEADLINE

    while time.time() < deadline:
        size = virsh_screenshot_size(vm, snap)
        print(f"[luks-unlock] screenshot: {size}B", flush=True)

        if not seen_content and size > 4096:
            seen_content = True
            print("[luks-unlock] Boot content visible (OVMF/bootloader)", flush=True)

        if seen_content and size <= 4096:
            print(
                f"[luks-unlock] Plymouth has the display — waiting {PLYMOUTH_WAIT}s...",
                flush=True,
            )
            time.sleep(PLYMOUTH_WAIT)
            print("[luks-unlock] Sending passphrase via virsh send-key...", flush=True)
            virsh_send_passphrase(vm, passphrase)
            print("[luks-unlock] Passphrase sent — waiting for boot...", flush=True)
            break

        time.sleep(POLL_INTERVAL)
    else:
        print("[luks-unlock] ERROR: Plymouth takeover never detected", file=sys.stderr)
        sys.exit(1)

    deadline = time.time() + BOOT_DEADLINE
    while time.time() < deadline:
        ip = virsh_dhcp_ip(mac)
        if ip:
            print(f"[luks-unlock] RESULT: boot succeeded — guest IP {ip}", flush=True)
            sys.exit(0)
        time.sleep(5)

    print("[luks-unlock] WARNING: passphrase sent but no DHCP lease within timeout", file=sys.stderr)
    sys.exit(2)


def run_qemu(monitor_sock: str, passphrase: str, serial_log: str):
    snap = "/tmp/luks-unlock-snap.ppm"

    # Plymouth detection strategy
    # ----------------------------
    # QEMU with -display none renders very dim (brightness 0–5 for all phases).
    # We cannot distinguish OVMF from Plymouth by absolute brightness, so we use
    # two criteria instead:
    #
    #   1. had_content: at least one poll returned brightness > 0.5, meaning the
    #      VM has started rendering something (rules out the all-zeros framebuffer
    #      right after QEMU starts).
    #
    #   2. hash stability: the screendump MD5 has not changed for STABLE_POLLS
    #      consecutive polls.  Plymouth passphrase prompt is a static screen
    #      (no animation) so it stabilises quickly; OVMF and early boot are
    #      actively changing.
    CONTENT_THRESHOLD = 0.5   # any non-zero rendering
    STABLE_POLLS      = 2     # consecutive identical-hash polls → Plymouth waiting
                              # (≥ 6 s at POLL_INTERVAL=3)

    prompt_wait = int(os.environ.get("LUKS_PROMPT_WAIT") or 0)

    def answer_prompt():
        hold_at_prompt(serial_log, prompt_wait)
        print("[luks-unlock] Sending passphrase via QEMU monitor sendkey...", flush=True)
        qemu_send_passphrase(monitor_sock, passphrase)

    print(f"[luks-unlock] qemu mode — watching monitor {monitor_sock}...", flush=True)
    deadline = time.time() + PROMPT_DEADLINE

    had_content = False
    stable_count = 0
    prev_hash = ""

    while time.time() < deadline:
        # Primary path: detect Plymouth passphrase prompt via serial log.
        # With console=tty0 console=ttyS0 in the BLS entry, Plymouth writes
        # the prompt to serial.  Input still comes from tty0, so sendkey works.
        # Graphical splash: Plymouth ignores the serial console
        # (plymouth.ignore-serial-consoles), so the prompt is not on serial.
        # The `ohio` theme's fireflies never stop, so no two frames match:
        # its passphrase box on screen says it is asking. Failing that, the
        # watermark once systemd has logged the cryptsetup unit.
        watermark = os.environ.get("OHIO_PLYMOUTH_WATERMARK", "")
        if (watermark and qemu_screendump(monitor_sock, snap)[0] >= 0
                and any_watermark_shown(snap, watermark)
                and (entry_box_shown(snap, os.environ.get("OHIO_PLYMOUTH_ENTRY", ""))
                     or "Starting systemd-cryptsetup@" in serial_text(serial_log))):
            print("[luks-unlock] Plymouth splash asking for the passphrase", flush=True)
            print(f"[luks-unlock] Waiting {PLYMOUTH_WAIT}s for the prompt to draw...", flush=True)
            time.sleep(PLYMOUTH_WAIT)
            qemu_screendump(monitor_sock, "/tmp/luks-screenshot-plymouth.ppm")
            answer_prompt()
            print("[luks-unlock] Passphrase sent — watching for boot...", flush=True)
            break

        serial_result = qemu_check_serial(serial_log)
        if serial_result == "plymouth":
            print("[luks-unlock] Plymouth passphrase prompt detected via serial", flush=True)
            brightness, md5 = qemu_screendump(monitor_sock, snap)
            try:
                import shutil
                shutil.copy2(snap, "/tmp/luks-screenshot-plymouth.ppm")
            except OSError:
                pass
            print(f"[luks-unlock] Waiting {PLYMOUTH_WAIT}s for Plymouth to settle...", flush=True)
            time.sleep(PLYMOUTH_WAIT)
            answer_prompt()
            print("[luks-unlock] Passphrase sent — watching for boot...", flush=True)
            break

        brightness, md5 = qemu_screendump(monitor_sock, snap)
        print(f"[luks-unlock] screendump brightness={brightness:.2f} hash={md5[:8]}", flush=True)

        if brightness < 0:
            # Failed to read/parse screendump — socket not ready yet
            stable_count = 0
            time.sleep(POLL_INTERVAL)
            continue

        if not had_content and brightness > CONTENT_THRESHOLD:
            had_content = True
            print(f"[luks-unlock] VM is rendering (brightness {brightness:.2f})", flush=True)

        # Track hash stability only after the framebuffer has any content
        if had_content:
            if md5 == prev_hash:
                stable_count += 1
            else:
                stable_count = 0
            prev_hash = md5

        # Fallback: detect Plymouth via framebuffer stability (no serial console)
        if had_content and stable_count >= STABLE_POLLS:
            print(
                f"[luks-unlock] Plymouth prompt stable"
                f" (brightness={brightness:.2f}, {stable_count} identical polls)",
                flush=True,
            )
            # Save a copy of the Plymouth screendump for CI diagnostics
            try:
                import shutil
                shutil.copy2(snap, "/tmp/luks-screenshot-plymouth.ppm")
            except OSError:
                pass
            print(f"[luks-unlock] Waiting {PLYMOUTH_WAIT}s for Plymouth to settle...", flush=True)
            time.sleep(PLYMOUTH_WAIT)
            answer_prompt()
            print("[luks-unlock] Passphrase sent — watching for boot...", flush=True)
            break

        time.sleep(POLL_INTERVAL)
    else:
        print("[luks-unlock] ERROR: Plymouth takeover never detected", file=sys.stderr)
        sys.exit(1)

    # Do not photograph secret entry or an unconfirmed post-secret screen.
    # An installed-OS serial marker establishes that the initramfs prompt
    # is gone; only then may the existing stable-GUI capture resume.
    try:
        run_wait_boot(monitor_sock, "/tmp/luks-screenshot-final.ppm", serial_log)
    except SystemExit:
        sys.exit(2)
    sys.exit(0)


def run_wait_live(monitor_sock: str, screenshot_path: str, serial_log: str = ""):
    """Wait for the live boot screen to become bright and stable.

    This ensures that when we capture the live-boot screenshot for CI/PR
    diagnostics, the installer GUI (or at least a fully rendered desktop)
    is actually loaded and visible, rather than just a black screen or
    a transitional boot logo.

    Once serial_log says GNOME Initial Setup is running, bright frames need
    not be identical: its welcome page changes language every 5 s, so three
    identical polls never happen there (#489).
    """
    print(f"[luks-unlock] wait-live mode — watching monitor {monitor_sock}...", flush=True)

    CONTENT_THRESHOLD = 1.5
    STABLE_POLLS      = 2
    POLL_INTERVAL     = 3
    # Wait up to 5 minutes (300 seconds) for the GUI to load and stabilize
    timeout = time.time() + 300

    stable_count = 0
    prev_hash = ""
    snap = "/tmp/luks-live-boot-snap.ppm"

    while time.time() < timeout:
        brightness, md5 = qemu_screendump(monitor_sock, snap)
        print(f"[luks-unlock] wait-live: brightness={brightness:.2f} hash={md5[:8]}", flush=True)

        if brightness < 0:
            # Screendump failed (socket not ready, etc.)
            stable_count = 0
            time.sleep(POLL_INTERVAL)
            continue

        # Preserve the latest captured frame (even dark frames below
        # CONTENT_THRESHOLD) for timeout diagnostics. A failed capture must
        # not pass the gate.
        import shutil
        shutil.copy2(snap, screenshot_path)

        # Is the screen bright enough?
        if brightness >= CONTENT_THRESHOLD:
            # Yes! Save the md5 and let's check stability.
            animated = bool(serial_log) and "OHIO_INITIAL_SETUP_OK" in serial_text(serial_log)
            if prev_hash and (animated or md5 == prev_hash):
                stable_count += 1
            else:
                stable_count = 0
            prev_hash = md5

            if stable_count >= STABLE_POLLS:
                print(f"[luks-unlock] Live boot GUI stable (brightness={brightness:.2f}, {stable_count + 1} polls)", flush=True)
                return
        else:
            # Screen is dark/black (boot splash, blank screen, or screen saver)
            stable_count = 0
            prev_hash = ""

        time.sleep(POLL_INTERVAL)

    if prev_hash:
        print("[luks-unlock] ERROR: wait-live timed out — screen never stabilized. Latest bright frame retained for diagnostics.", file=sys.stderr)
    else:
        print("[luks-unlock] ERROR: wait-live timed out — screen never reached brightness threshold.", file=sys.stderr)
    sys.exit(1)


def run_wait_boot(monitor_sock: str, screenshot_path: str, serial_log: str):
    """Require an installed-OS boot marker followed by a stable rendered GUI."""
    deadline = time.time() + BOOT_DEADLINE
    print(f"[luks-unlock] Waiting for installed boot via {serial_log}...", flush=True)
    while time.time() < deadline:
        state = qemu_check_serial(serial_log)
        if state == "emergency":
            print("[luks-unlock] ERROR: installed system entered emergency mode", file=sys.stderr)
            sys.exit(1)
        if state in ("gdm", "sddm", "gnome-initial-setup", "login", "initial-setup-proof"):
            print(f"[luks-unlock] Boot marker {state!r}; requiring a stable GUI...", flush=True)
            run_wait_live(monitor_sock, screenshot_path, serial_log)
            print("[luks-unlock] Installed system booted successfully", flush=True)
            return
        time.sleep(POLL_INTERVAL)
    print(f"[luks-unlock] ERROR: no installed boot marker after {BOOT_DEADLINE}s; see {serial_log}",
          file=sys.stderr)
    sys.exit(1)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(1)

    mode = sys.argv[1]

    if mode == "libvirt":
        if len(sys.argv) < 5:
            print("Usage: luks-unlock.py libvirt <vm> <passphrase> <mac>", file=sys.stderr)
            sys.exit(1)
        run_libvirt(sys.argv[2], sys.argv[3], sys.argv[4])

    elif mode == "qemu":
        if len(sys.argv) < 5:
            print("Usage: luks-unlock.py qemu <monitor-sock> <passphrase> <serial-log>", file=sys.stderr)
            sys.exit(1)
        run_qemu(sys.argv[2], sys.argv[3], sys.argv[4])

    elif mode == "wait-live":
        if len(sys.argv) < 4:
            print("Usage: luks-unlock.py wait-live <monitor-sock> <screenshot-path>", file=sys.stderr)
            sys.exit(1)
        run_wait_live(sys.argv[2], sys.argv[3])

    elif mode == "splash-check":
        if len(sys.argv) < 5:
            print("Usage: luks-unlock.py splash-check <plymouth-screenshot.ppm> <serial-log> <watermark.ppm>",
                  file=sys.stderr)
            sys.exit(1)
        run_splash_check(sys.argv[2], sys.argv[3], sys.argv[4])

    elif mode == "wait-boot":
        if len(sys.argv) < 5:
            print("Usage: luks-unlock.py wait-boot <monitor-sock> <screenshot-path> <serial-log>", file=sys.stderr)
            sys.exit(1)
        run_wait_boot(sys.argv[2], sys.argv[3], sys.argv[4])

    else:
        print(f"Unknown mode: {mode!r}. Use 'libvirt', 'qemu', 'wait-live', 'wait-boot' or 'splash-check'.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
