"""Offline tests for the GUI-driven plain install gate (issue #471).

Exercises scripts/gui-install-guest.py's wizard state machine against fake
AT-SPI accessible trees (no QEMU, KVM, display server, or Flatpak needed) and
verifies the CI wiring in test-plain-install.yml and promote-stable.yml.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
import shlex
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


def load_gui_driver():
    spec = importlib.util.spec_from_file_location(
        "gui_install_guest", ROOT / "scripts" / "gui-install-guest.py"
    )
    if spec is None or spec.loader is None:
        raise AssertionError("Cannot load scripts/gui-install-guest.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["gui_install_guest"] = module
    writes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = writes
    return module


class FakeStates:
    def __init__(self, *states: str):
        self._states = set(states)

    def contains(self, state: str) -> bool:
        return state in self._states

    def get_states(self) -> list[str]:
        return sorted(self._states)


class FakeExtents:
    def __init__(self, x: int = 0, y: int = 0, width: int = 100, height: int = 30):
        self.x = x
        self.y = y
        self.width = width
        self.height = height


class FakeComponent:
    def __init__(self, extents: FakeExtents, on_focus=None, focus_error=None):
        self._extents = extents
        self._on_focus = on_focus
        self._focus_error = focus_error

    def get_extents(self, _coord_type) -> FakeExtents:
        return self._extents

    def grab_focus(self) -> bool:
        if self._focus_error is not None:
            raise self._focus_error
        if self._on_focus:
            self._on_focus()
        return True


class FakeAction:
    def __init__(self, name: str, callback):
        self._name = name
        self._callback = callback

    def get_n_actions(self) -> int:
        return 1

    def get_action_name(self, index: int) -> str:
        return self._name if index == 0 else ""

    def do_action(self, index: int) -> bool:
        if index != 0:
            return False
        self._callback()
        return True


class FakeEditable:
    def __init__(self, node: "FakeNode"):
        self._node = node

    def set_text_contents(self, text: str) -> bool:
        self._node.text_value = text
        if self._node.on_text:
            self._node.on_text(text)
        return True


class FakeText:
    def __init__(self, node: "FakeNode"):
        self._node = node

    def get_character_count(self) -> int:
        return len(self._node.text_value)

    def get_text(self, start: int, end: int) -> str:
        return self._node.text_value[start:] if end < 0 else self._node.text_value[start:end]


class FakeSelection:
    def __init__(self, node: "FakeNode"):
        self._node = node

    def select_child(self, child_index: int) -> bool:
        if 0 <= child_index < len(self._node.children):
            child = self._node.children[child_index]
            if self._node.on_select_child:
                self._node.on_select_child(child_index, child)
                return True
        return False


class FakeNode:
    def __init__(
        self,
        name: str = "",
        role: str = "panel",
        *,
        description: str = "",
        states: tuple[str, ...] = ("visible", "showing", "enabled", "sensitive"),
        extents: FakeExtents | None = None,
        children: list["FakeNode"] | None = None,
        on_activate=None,
        on_focus=None,
        focus_error=None,
        on_text=None,
        on_select_child=None,
        text_value: str = "",
        editable: bool = False,
        has_text: bool = False,
    ):
        self._name = name
        self._role = role
        self._description = description
        self.states = set(states)
        self._extents = extents or FakeExtents()
        self.children = list(children or [])
        self.on_activate = on_activate
        self.on_focus = on_focus
        self.focus_error = focus_error
        self.on_text = on_text
        self.on_select_child = on_select_child
        self.text_value = text_value
        self._editable = editable
        self._has_text = has_text or editable

    def get_name(self) -> str:
        return self._name

    def get_description(self) -> str:
        return self._description

    def get_role(self) -> str:
        return self._role

    def get_state_set(self) -> FakeStates:
        return FakeStates(*self.states)

    def get_role_name(self) -> str:
        return self._role

    def get_child_count(self) -> int:
        return len(self.children)

    def get_child_at_index(self, idx: int) -> "FakeNode":
        return self.children[idx]

    def get_component_iface(self):
        return FakeComponent(self._extents, self.on_focus, self.focus_error)

    def get_action_iface(self):
        return FakeAction("click", self.on_activate) if self.on_activate else None

    def get_editable_text_iface(self):
        return FakeEditable(self) if self._editable else None

    def get_text_iface(self):
        return FakeText(self) if self._has_text else None

    def get_selection_iface(self):
        return FakeSelection(self) if self.on_select_child else None


class FakeAtspi:
    class StateType:
        VISIBLE = "visible"
        SHOWING = "showing"
        SENSITIVE = "sensitive"
        CHECKED = "checked"
        ACTIVE = "active"
        FOCUSED = "focused"

    class Role:
        FRAME = "frame"
        WINDOW = "window"
        DIALOG = "dialog"
        PUSH_BUTTON = "push_button"
        TOGGLE_BUTTON = "toggle_button"
        RADIO_BUTTON = "radio_button"
        CHECK_BOX = "check_box"
        SWITCH = "switch"
        LIST = "list"
        LIST_ITEM = "list_item"
        TEXT = "text"
        PASSWORD_TEXT = "password_text"
        ENTRY = "entry"
        LABEL = "label"

    class CoordType:
        WINDOW = 1

    class KeySynthType:
        PRESSRELEASE = "pressrelease"

    key_events: list = []

    @classmethod
    def generate_keyboard_event(cls, keyval, keystring, synth_type):
        cls.key_events.append((keyval, synth_type))
        return True


class HostKeys(io.StringIO):
    """Stands in for plain-install-qemu.sh: hands each requested key on."""

    def __init__(self, on_key):
        super().__init__()
        self._on_key = on_key
        self._seen = 0

    def write(self, s):
        n = super().write(s)
        lines = self.getvalue().splitlines()
        for line in lines[self._seen:]:
            if line.startswith("[gui-install] Requesting host sendkey: "):
                self._on_key(line.split(": ", 1)[1])
        self._seen = len(lines)
        return n


class BundlePages:
    """The disk and encryption pages as the pinned installer bundle draws them.

    The disk page is always shown and has no button of its own: the header
    Next opens the "Confirm Changes" dialog. Encryption is one radio row per
    choice with Passphrase preselected, so Next is insensitive until another
    row is checked. No row or radio has AT-SPI actions; only Return on the
    focused one checks it.
    """

    CHOICES = ("No encryption", "Passphrase")

    def __init__(self, test, *, disks=("/dev/vda",), checked_disk="/dev/vda",
                 grab_focus_works=True, focus=None):
        self.test = test
        self.disks = disks
        self.checked_disk = checked_disk
        self.encryption = "Passphrase"
        self.grab_focus_works = grab_focus_works
        self.focus = focus
        self.page = "disk"
        self.sendkeys = []
        self.disk_next = 0
        self.confirmed = []
        # Polls that still show the old page after a click.
        self.dialog_delay = 0
        self.close_delay = 0
        self._pending = []

    def _go_after(self, polls, page):
        self._pending = [polls, page]

    def _row(self, title, key, checked, labels=()):
        base = ("visible", "showing", "enabled", "sensitive")
        focused = ("focused",) if self.focus == key else ()
        if self.grab_focus_works:
            focus = {"on_focus": lambda: setattr(self, "focus", key)}
        else:
            focus = {"focus_error": RuntimeError("atspi_error")}
        radio = FakeNode(
            "", FakeAtspi.Role.RADIO_BUTTON,
            states=base + (("checked",) if checked else ()), **focus,
        )
        return FakeNode(
            title, FakeAtspi.Role.LIST_ITEM, states=base + focused,
            children=[radio, *(FakeNode(t, FakeAtspi.Role.LABEL) for t in (title, *labels))],
        )

    def window(self):
        if self._pending:
            if self._pending[0] <= 0:
                self.page = self._pending[1]
                self._pending = []
            else:
                self._pending[0] -= 1
        if self.page in ("disk", "modal"):
            rows = [
                self._row("QEMU HARDDISK", ("disk", d), self.checked_disk == d,
                          (f"64.0 GB \u00b7 {d}",))
                for d in self.disks
            ]
            nodes = [
                FakeNode("Install Location", FakeAtspi.Role.LABEL),
                FakeNode("", FakeAtspi.Role.LIST, children=rows),
            ]
            if self.page == "modal":
                nodes += [
                    FakeNode("Confirm Changes", FakeAtspi.Role.LABEL),
                    FakeNode("Cancel", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: None),
                    FakeNode("Confirm Changes", FakeAtspi.Role.PUSH_BUTTON, on_activate=self._confirm),
                ]
            return self.test._window_with_pages(
                nodes, next_sensitive=self.checked_disk is not None, on_next=self._disk_next
            )
        rows = [
            self._row(c, ("encryption", i), self.encryption == c)
            for i, c in enumerate(self.CHOICES)
        ]
        return self.test._window_with_pages(
            [
                FakeNode("Disk Encryption", FakeAtspi.Role.LABEL),
                FakeNode("", FakeAtspi.Role.LIST, children=rows),
            ],
            next_sensitive=self.encryption == "No encryption",
            on_next=lambda: setattr(self, "page", "user"),
        )

    def _disk_next(self):
        self.disk_next += 1
        self._go_after(self.dialog_delay, "modal")

    def _confirm(self):
        self.confirmed.append(self.checked_disk)
        self._go_after(self.close_delay, "encryption")

    def key(self, key):
        self.sendkeys.append(key)
        if self.focus is None:
            if key == "tab":
                self.focus = ("disk", self.disks[0]) if self.page == "disk" else ("encryption", 0)
            return
        page, which = self.focus
        if key in ("up", "down") and page == "encryption":
            step = -1 if key == "up" else 1
            self.focus = (page, max(0, min(which + step, len(self.CHOICES) - 1)))
        elif key == "ret" and page == "disk":
            self.checked_disk = which
        elif key == "ret":
            self.encryption = self.CHOICES[which]


class GuiInstallTests(unittest.TestCase):
    def setUp(self):
        self.drv = load_gui_driver()

    def _window_with_pages(self, pages, *, next_sensitive=True, on_next=None):
        next_states = ["visible", "showing", "enabled"]
        if next_sensitive:
            next_states.append("sensitive")
        self.btn_next = FakeNode(
            "Next",
            FakeAtspi.Role.PUSH_BUTTON,
            states=tuple(next_states),
            extents=FakeExtents(820, 10, 60, 30),
            on_activate=on_next,
        )
        return FakeNode(
            "Installer",
            FakeAtspi.Role.FRAME,
            extents=FakeExtents(0, 0, 900, 680),
            children=[self.btn_next, *pages],
        )

    def test_drives_full_wizard_from_welcome_to_done_with_btrfs_summary(self):
        state = {"page": "welcome", "lang_picked": False, "kb_picked": False, "user": {}}
        bundle = BundlePages(self)

        def make_page():
            p = state["page"]
            if p == "bundle":
                if bundle.page == "user":
                    p = state["page"] = "user"
                else:
                    return bundle.window()
            if p == "welcome":
                row = FakeNode(
                    "Install Installs to your internal disk",
                    FakeAtspi.Role.LIST_ITEM,
                    on_activate=lambda: state.__setitem__("page", "language"),
                )
                return self._window_with_pages([row], next_sensitive=False)
            if p == "language":
                radio = FakeNode(
                    "English (United States) en_US.UTF-8",
                    FakeAtspi.Role.RADIO_BUTTON,
                    on_activate=lambda: state.__setitem__("lang_picked", True),
                )
                return self._window_with_pages(
                    [FakeNode("Select your language", FakeAtspi.Role.LABEL), radio],
                    next_sensitive=state["lang_picked"],
                    on_next=lambda: state.__setitem__("page", "keyboard"),
                )
            if p == "keyboard":
                radio = FakeNode(
                    "English (US)",
                    FakeAtspi.Role.RADIO_BUTTON,
                    states=("visible", "showing", "sensitive")
                    + (("checked",) if state["kb_picked"] else ()),
                    on_activate=lambda: state.__setitem__("kb_picked", True),
                )
                return self._window_with_pages(
                    [FakeNode("Keyboard Layout", FakeAtspi.Role.LABEL), radio],
                    next_sensitive=state["kb_picked"],
                    on_next=lambda: state.__setitem__("page", "timezone"),
                )
            if p == "timezone":
                radio = FakeNode(
                    "New York",
                    FakeAtspi.Role.RADIO_BUTTON,
                    states=("visible", "showing", "sensitive")
                    + (("checked",) if state.get("tz_picked") else ()),
                    on_activate=lambda: state.__setitem__("tz_picked", True),
                )
                return self._window_with_pages(
                    [FakeNode("Date & Time", FakeAtspi.Role.LABEL), radio],
                    next_sensitive=True,
                    on_next=lambda: state.__setitem__("page", "qr"),
                )
            if p == "qr":
                skip = FakeNode(
                    "Skip",
                    FakeAtspi.Role.PUSH_BUTTON,
                    on_activate=lambda: state.__setitem__("page", "bundle"),
                )
                return self._window_with_pages([skip], next_sensitive=True, on_next=lambda: state.__setitem__("page", "bundle"))
            if p == "user":
                def setter(field):
                    return lambda val: state["user"].__setitem__(field, val)

                entries = [
                    FakeNode("Create User", FakeAtspi.Role.LABEL),
                    FakeNode("Name", FakeAtspi.Role.LIST_ITEM, children=[FakeNode("", FakeAtspi.Role.TEXT, editable=True, on_text=setter("name"))]),
                    FakeNode("Username", FakeAtspi.Role.LIST_ITEM, children=[FakeNode("", FakeAtspi.Role.TEXT, editable=True, on_text=setter("user"))]),
                    FakeNode("Password", FakeAtspi.Role.LIST_ITEM, children=[FakeNode("", FakeAtspi.Role.PASSWORD_TEXT, editable=True, on_text=setter("pw"))]),
                    FakeNode("Confirm Password", FakeAtspi.Role.LIST_ITEM, children=[FakeNode("", FakeAtspi.Role.PASSWORD_TEXT, editable=True, on_text=setter("pw2"))]),
                ]
                ready = (
                    state["user"].get("user") == "ohiotest"
                    and state["user"].get("pw") == "ohiotest"
                    and state["user"].get("pw2") == "ohiotest"
                )
                return self._window_with_pages(
                    entries,
                    next_sensitive=ready,
                    on_next=lambda: state.__setitem__("page", "confirm"),
                )
            if p == "confirm":
                rows = [
                    FakeNode("Confirm installation", FakeAtspi.Role.LABEL),
                    FakeNode("Target disk", FakeAtspi.Role.LIST_ITEM, description="/dev/vda (64 GiB)"),
                    FakeNode("Filesystem", FakeAtspi.Role.LIST_ITEM, description="Btrfs"),
                    FakeNode("Image", FakeAtspi.Role.LIST_ITEM, description="Ohio (ghcr.io/tuna-os/ohio:stable)"),
                    FakeNode(
                        "Install",
                        FakeAtspi.Role.PUSH_BUTTON,
                        on_activate=lambda: state.__setitem__("page", "done"),
                    ),
                ]
                return self._window_with_pages(rows, next_sensitive=False)
            if p == "done":
                return self._window_with_pages(
                    [
                        FakeNode("Finished!", FakeAtspi.Role.LABEL),
                        FakeNode("Reboot Now", FakeAtspi.Role.PUSH_BUTTON),
                    ],
                    next_sensitive=False,
                )
            raise AssertionError(p)

        with contextlib.redirect_stdout(HostKeys(bundle.key)):
            outcome = self.drv.drive_wizard(
                get_window=make_page,
                atspi=FakeAtspi,
                fullname="Ohio Test",
                username="ohiotest",
                password="ohiotest",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=5.0,
                stall_timeout=1.0,
                welcome_settle=0.0,
            )
        self.assertTrue(outcome["finished"])
        self.assertEqual(bundle.confirmed, ["/dev/vda"])
        self.assertEqual(bundle.encryption, "No encryption")
        # The untouched welcome Return (#570), then the encryption row.
        self.assertEqual(bundle.sendkeys, ["ret", "ret"])
        self.assertEqual(state["user"]["user"], "ohiotest")
        self.assertEqual(state["page"], "done")

    def _drive_bundle_pages(self, bundle, *, welcome_settle=0.0):
        """Run from the disk page until the user page shows."""

        def get_window():
            win = bundle.window()
            if bundle.page != "user":
                return win
            return self._window_with_pages(
                [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
            )

        with contextlib.redirect_stdout(HostKeys(bundle.key)):
            outcome = self._drive_bundle(get_window, welcome_settle)
        self.assertTrue(outcome["finished"])

    def _drive_bundle(self, get_window, welcome_settle=0.0):
        return self.drv.drive_wizard(
            get_window=get_window,
            atspi=FakeAtspi,
            fullname="Test",
            username="tester",
            password="tester",
            expected_image="ghcr.io/tuna-os/ohio:stable",
            poll_interval=0.01,
            timeout=15.0,
            stall_timeout=2.0,
            welcome_settle=welcome_settle,
        )

    def test_disk_page_checks_vda_before_next_when_another_disk_is_checked(self):
        bundle = BundlePages(self, disks=("/dev/sda", "/dev/vda"), checked_disk="/dev/sda")
        self._drive_bundle_pages(bundle)
        self.assertEqual(bundle.confirmed, ["/dev/vda"])

    def test_disk_page_never_presses_next_without_vda(self):
        bundle = BundlePages(self, disks=("/dev/sda",), checked_disk="/dev/sda")
        with self.assertRaisesRegex(RuntimeError, "stalled.*last stage: disk"):
            self._drive_bundle(bundle.window)
        self.assertEqual(bundle.disk_next, 0)

    def test_disk_page_fails_fast_without_an_eligible_disk(self):
        for title in ("No disks detected", "No eligible disks", "Could not detect disks"):
            with self.subTest(title=title):
                win = self._window_with_pages(
                    [
                        FakeNode("Install Location", FakeAtspi.Role.LABEL),
                        FakeNode(title, FakeAtspi.Role.LIST_ITEM),
                    ],
                    next_sensitive=False,
                )
                with self.assertRaisesRegex(RuntimeError, "no eligible disk"):
                    self._drive_bundle(lambda: win)

    def test_slow_dialog_gets_one_next_and_one_confirm(self):
        # A second Next would stack a second dialog, and a second Confirm
        # would move the carousel past the encryption page.
        bundle = BundlePages(self)
        bundle.dialog_delay = bundle.close_delay = 5
        self._drive_bundle_pages(bundle, welcome_settle=0.3)
        self.assertEqual(bundle.disk_next, 1)
        self.assertEqual(bundle.confirmed, ["/dev/vda"])

    def test_encryption_page_walks_up_to_no_encryption_when_grab_focus_fails(self):
        self.drv.WALK_KEY_INTERVAL = 0.0
        bundle = BundlePages(self, grab_focus_works=False, focus=("encryption", 1))
        bundle.page = "encryption"
        self._drive_bundle_pages(bundle)
        self.assertEqual(bundle.encryption, "No encryption")
        self.assertEqual(bundle.sendkeys, ["up", "ret"])

    def test_confirm_page_rejects_xfs_fallback(self):
        win = self._window_with_pages(
            [
                FakeNode("Confirm installation", FakeAtspi.Role.LABEL),
                FakeNode("Filesystem", FakeAtspi.Role.LIST_ITEM, description="XFS"),
                FakeNode("Image", FakeAtspi.Role.LIST_ITEM, description="Ohio"),
                FakeNode("Install", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: None),
            ],
            next_sensitive=False,
        )
        with self.assertRaisesRegex(RuntimeError, "XFS|Btrfs"):
            self.drv.drive_wizard(
                get_window=lambda: win,
                atspi=FakeAtspi,
                fullname="Ohio Test",
                username="ohiotest",
                password="ohiotest",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=2.0,
            )

    def _drive_confirm(self, win_or_factory, *, timeout=2.0):
        get_window = win_or_factory if callable(win_or_factory) else lambda: win_or_factory
        return self.drv.drive_wizard(
            get_window=get_window,
            atspi=FakeAtspi,
            fullname="Ohio Test",
            username="ohiotest",
            password="ohiotest",
            expected_image="ghcr.io/tuna-os/ohio:stable",
            poll_interval=0.0,
            timeout=timeout,
            welcome_settle=0.0,
        )

    def _installer_confirm_page(self, filesystem, on_install):
        """The confirm page as bootc-installer 3.0.0 shows it: the heading is
        "Install Ohio", not the template's "Confirm installation"."""
        below_fold = ("visible", "sensitive")
        return self._window_with_pages(
            [
                FakeNode("Install Ohio", FakeAtspi.Role.LABEL),
                FakeNode("Summary", FakeAtspi.Role.LABEL),
                FakeNode(
                    "Filesystem",
                    FakeAtspi.Role.LIST_ITEM,
                    states=below_fold,
                    extents=FakeExtents(0, 700, 400, 40),
                    children=[FakeNode(filesystem, FakeAtspi.Role.LABEL, states=below_fold)],
                ),
                FakeNode("What the install changes", FakeAtspi.Role.LABEL),
                FakeNode("Install", FakeAtspi.Role.PUSH_BUTTON, on_activate=on_install),
                FakeNode("Install from: ghcr.io/tuna-os/ohio:stable", FakeAtspi.Role.LIST_ITEM),
            ],
            next_sensitive=False,
        )

    def test_confirm_page_headed_install_ohio_is_verified_before_install(self):
        clicks = []
        win = self._installer_confirm_page("XFS", lambda: clicks.append("install"))
        with self.assertRaisesRegex(RuntimeError, "XFS"):
            self._drive_confirm(win)
        self.assertEqual(clicks, [])

    def test_confirm_page_headed_install_ohio_installs_a_btrfs_summary(self):
        state = {"done": False}
        confirm = self._installer_confirm_page("Btrfs", lambda: state.update(done=True))
        done = self._window_with_pages(
            [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            outcome = self._drive_confirm(lambda: done if state["done"] else confirm)
        self.assertTrue(outcome["finished"])
        self.assertIn("Stage: confirm", out.getvalue())

    def test_done_page_headed_is_installed_finishes_without_restarting(self):
        # The Done page as the accessible tree showed it after "Installation
        # complete!": no "Finished!" label and no "Reboot Now" button.
        clicks = []
        done = self._window_with_pages(
            [
                FakeNode("Ohio is installed", FakeAtspi.Role.LABEL),
                FakeNode("Remove the installation media and restart the computer.", FakeAtspi.Role.LABEL),
                FakeNode("Show Log", FakeAtspi.Role.PUSH_BUTTON),
                FakeNode("Restart now", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: clicks.append("restart")),
            ],
            next_sensitive=False,
        )
        outcome = self._drive_confirm(done)
        self.assertTrue(outcome["finished"])
        self.assertEqual(clicks, [])

    def test_welcome_fallback_never_clicks_install_after_a_later_stage(self):
        clicks = []
        seen = {"user": False}
        user = self._window_with_pages(
            [FakeNode("Create User", FakeAtspi.Role.LABEL)], next_sensitive=False
        )
        unknown = self._window_with_pages(
            [FakeNode("Install", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: clicks.append("install"))],
            next_sensitive=False,
        )

        def get_window():
            if not seen["user"]:
                seen["user"] = True
                return user
            return unknown

        with self.assertRaises(TimeoutError):
            self._drive_confirm(get_window, timeout=0.2)
        self.assertEqual(clicks, [])

    def test_fails_fast_on_installation_failed(self):
        win = self._window_with_pages(
            [
                FakeNode("Installation Failed", FakeAtspi.Role.LABEL),
                FakeNode("Try Again", FakeAtspi.Role.PUSH_BUTTON),
            ],
            next_sensitive=False,
        )
        with self.assertRaisesRegex(RuntimeError, "failed"):
            self.drv.drive_wizard(
                get_window=lambda: win,
                atspi=FakeAtspi,
                fullname="Ohio Test",
                username="ohiotest",
                password="ohiotest",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=2.0,
            )

    def test_find_choice_row_prefers_en_us_even_when_scrolled_below_viewport(self):
        aa_row = FakeNode(
            "Afar (Djibouti) aa_DJ.UTF-8",
            FakeAtspi.Role.RADIO_BUTTON,
            states=("visible", "showing", "enabled", "sensitive"),
            on_activate=lambda: None,
        )
        en_row = FakeNode(
            "English (United States) en_US.UTF-8",
            FakeAtspi.Role.RADIO_BUTTON,
            # Scrolled below viewport: VISIBLE without SHOWING, same x bounds.
            states=("visible", "enabled", "sensitive"),
            extents=FakeExtents(40, 900, 400, 40),
            on_activate=lambda: None,
        )
        win = self._window_with_pages([aa_row, en_row])
        picked = self.drv.find_choice_row(
            win, FakeAtspi, 900, ("en_us.utf-8", "english (united states)", "english")
        )
        self.assertIs(picked, en_row)

    def _welcome_window(self, on_row_action=None, on_focus=None, focus_error=None):
        row = FakeNode(
            "Install Installs to your internal disk",
            FakeAtspi.Role.LIST_ITEM,
            on_activate=on_row_action or (lambda: None),
            on_focus=on_focus,
            focus_error=focus_error,
        )
        return self._window_with_pages([row], next_sensitive=False)

    def _drive_unclicked_return(self, *, advances: bool):
        """Drive a welcome page that does or does not take the untouched Return.

        The page has a sensitive Next, so anything the driver does to the
        window before that Return shows up in events.
        """
        events = []
        state = {"page": "welcome"}

        def on_key(key):
            events.append(f"host {key}")
            if advances:
                state["page"] = "language"

        welcome = self._window_with_pages(
            [
                FakeNode(
                    "Install Installs to your internal disk",
                    FakeAtspi.Role.LIST_ITEM,
                    states=("visible", "showing", "enabled", "sensitive", "focused"),
                    on_activate=lambda: events.append("action"),
                    on_focus=lambda: events.append("grab_focus"),
                )
            ],
            on_next=lambda: events.append("next"),
        )
        done = self._window_with_pages(
            [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
        )
        language = self._window_with_pages(
            [FakeNode("Select your language", FakeAtspi.Role.LABEL)], next_sensitive=False
        )
        desktop = FakeNode(children=[FakeNode("bootc-installer", children=[welcome])])

        class DesktopAtspi(FakeAtspi):
            key_events: list = []

            @staticmethod
            def get_desktop(_index):
                return desktop

        out = HostKeys(on_key)

        def get_window():
            if state["page"] == "welcome":
                return welcome
            # The language page stays until the result is in, then finish.
            return done if "welcome unclicked Return:" in out.getvalue() else language

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            log = Path(tmp) / "atspi.log"
            kwargs = dict(
                get_window=get_window,
                atspi=DesktopAtspi,
                fullname="Test",
                username="tester",
                password="tester",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.01,
                timeout=10.0,
                stall_timeout=0.5,
                welcome_settle=0.05,
                atspi_log=str(log),
            )
            if advances:
                self.assertTrue(self.drv.drive_wizard(**kwargs)["finished"])
            else:
                with self.assertRaisesRegex(RuntimeError, "stalled"):
                    self.drv.drive_wizard(**kwargs)
            dump = log.read_text(encoding="utf-8")
        return events, out.getvalue(), dump

    def _assert_one_result(self, result, out, dump):
        for text in (out, dump):
            lines = [l for l in text.splitlines() if "welcome unclicked Return:" in l]
            self.assertEqual(len(lines), 1, lines)
            self.assertIn(f"welcome unclicked Return: {result}", lines[0])
            self.assertIn("focused=[list_item]", lines[0])

    def test_unclicked_return_that_advances_is_recorded(self):
        events, out, dump = self._drive_unclicked_return(advances=True)
        self.assertEqual(events, ["host ret"])
        self._assert_one_result("advanced", out, dump)

    def test_unclicked_return_that_does_not_advance_is_recorded_and_report_only(self):
        events, out, dump = self._drive_unclicked_return(advances=False)
        self._assert_one_result("did not advance", out, dump)
        # The existing methods carry on, and their host-sendkey still arrives.
        self.assertIn("action", events)
        self.assertIn("grab_focus", events)
        self.assertGreaterEqual(events.count("host ret"), 2)

    def test_nothing_touches_the_welcome_window_before_the_first_return(self):
        events, _out, dump = self._drive_unclicked_return(advances=False)
        self.assertEqual(events[0], "host ret", events)
        self.assertLess(
            dump.index("welcome focus before unclicked Return"),
            dump.index("welcome before action"),
        )

    def test_welcome_falls_back_to_keyboard_when_do_action_has_no_effect(self):
        state = {"page": "welcome", "focused": False}

        class KeyAtspi(FakeAtspi):
            key_events: list = []

            @classmethod
            def generate_keyboard_event(cls, keyval, keystring, synth_type):
                cls.key_events.append(keyval)
                if state["focused"] and keyval == 0xFF0D:
                    state["page"] = "done"
                return True

        def make_page():
            if state["page"] == "done":
                return self._window_with_pages(
                    [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
                )
            # do_action succeeds but does nothing; only focus plus Return advances.
            return self._welcome_window(
                on_focus=lambda: state.__setitem__("focused", True)
            )

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "atspi.log"
            outcome = self.drv.drive_wizard(
                get_window=make_page,
                atspi=KeyAtspi,
                fullname="Test",
                username="tester",
                password="tester",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=5.0,
                welcome_settle=0.0,
                atspi_log=str(log),
            )
            dump = log.read_text(encoding="utf-8")
        self.assertTrue(outcome["finished"])
        self.assertEqual(KeyAtspi.key_events, [0xFF0D])
        self.assertIn("stage welcome", dump)
        self.assertIn("[list_item]", dump)
        self.assertIn("actions=click", dump)
        self.assertIn("states=", dump)
        self.assertIn("description=", dump)

    def test_welcome_survives_grab_focus_error_and_still_sends_return(self):
        # In CI Component.grab_focus raised GLib.GError (atspi_error) and
        # killed the driver; the Return key must still be tried.
        state = {"page": "welcome"}

        class KeyAtspi(FakeAtspi):
            key_events: list = []

            @classmethod
            def generate_keyboard_event(cls, keyval, keystring, synth_type):
                cls.key_events.append(keyval)
                if keyval == 0xFF0D:
                    state["page"] = "done"
                return True

        def make_page():
            if state["page"] == "done":
                return self._window_with_pages(
                    [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
                )
            return self._welcome_window(focus_error=RuntimeError("atspi_error"))

        outcome = self.drv.drive_wizard(
            get_window=make_page,
            atspi=KeyAtspi,
            fullname="Test",
            username="tester",
            password="tester",
            expected_image="ghcr.io/tuna-os/ohio:stable",
            poll_interval=0.0,
            timeout=5.0,
            welcome_settle=0.0,
        )
        self.assertTrue(outcome["finished"])
        self.assertEqual(KeyAtspi.key_events, [0xFF0D])

    def test_welcome_survives_keyboard_synthesis_error_and_requests_host_sendkey(self):
        # Match gui-installer-atspi.log: Welcome row has LIST_ITEM role,
        # focused state, child labels, and NO AT-SPI actions; both grab_focus
        # and generate_keyboard_event fail on Wayland.
        state = {"page": "welcome", "sendkeys": []}

        class BrokenKeyAtspi(FakeAtspi):
            @classmethod
            def generate_keyboard_event(cls, keyval, keystring, synth_type):
                raise RuntimeError("wayland keyboard synthesis unsupported")

        def make_page():
            if state["page"] == "done":
                return self._window_with_pages(
                    [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
                )
            row = FakeNode(
                "Install Ohio",
                FakeAtspi.Role.LIST_ITEM,
                states=("visible", "showing", "enabled", "sensitive", "focusable", "focused"),
                children=[
                    FakeNode("Install Ohio", FakeAtspi.Role.LABEL),
                    FakeNode("Installs to your internal disk.", FakeAtspi.Role.LABEL),
                ],
                on_activate=None,
                focus_error=RuntimeError("atspi_error"),
            )
            return FakeNode(
                "bootc Installer",
                FakeAtspi.Role.FRAME,
                extents=FakeExtents(0, 0, 900, 680),
                children=[
                    row,
                    FakeNode("Power Off", FakeAtspi.Role.LIST_ITEM),
                    FakeNode("Credits", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: None),
                ],
            )

        # Simulate the host reading stdout and driving QEMU sendkey ret.
        class HostWatcher(io.StringIO):
            def write(self, s):
                n = super().write(s)
                # The first request is the untouched one (#570), which this
                # page ignores; advance on the host-sendkey method's.
                if self.getvalue().count("[gui-install] Requesting host sendkey: ret") > 1:
                    if "ret" not in state["sendkeys"]:
                        state["sendkeys"].append("ret")
                        state["page"] = "done"
                return n

        buf = HostWatcher()
        with contextlib.redirect_stdout(buf):
            outcome = self.drv.drive_wizard(
                get_window=make_page,
                atspi=BrokenKeyAtspi,
                fullname="Test",
                username="tester",
                password="tester",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=5.0,
                welcome_settle=0.0,
            )
        out = buf.getvalue()
        self.assertTrue(outcome["finished"])
        self.assertEqual(state["sendkeys"], ["ret"])
        self.assertIn("grab_focus", out)
        self.assertIn("generate_keyboard_event", out)

    def test_installing_stage_detected_without_cancel_button(self):
        # In gui-installer-atspi.log the Installing page has "Do not power off
        # the computer." and "Show Console Output", with no "Cancel" button.
        started = time.monotonic()

        def make_page():
            if time.monotonic() - started >= 0.25:
                return self._window_with_pages(
                    [
                        FakeNode("Finished!", FakeAtspi.Role.LABEL),
                        FakeNode("Reboot Now", FakeAtspi.Role.PUSH_BUTTON),
                    ],
                    next_sensitive=False,
                )
            return self._window_with_pages(
                [
                    FakeNode("Installing", FakeAtspi.Role.LABEL),
                    FakeNode("0:00 elapsed", FakeAtspi.Role.LABEL),
                    FakeNode("Do not power off the computer.", FakeAtspi.Role.LABEL),
                    FakeNode("Copy Console Log", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: None),
                    FakeNode("Show Console Output", FakeAtspi.Role.PUSH_BUTTON, on_activate=lambda: None),
                ],
                next_sensitive=False,
            )

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "atspi.log"
            outcome = self.drv.drive_wizard(
                get_window=make_page,
                atspi=FakeAtspi,
                fullname="Test",
                username="tester",
                password="tester",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.02,
                timeout=5.0,
                stall_timeout=0.1,
                atspi_log=str(log),
            )
            dump = log.read_text(encoding="utf-8")
        self.assertTrue(outcome["finished"])
        self.assertIn("stage installing", dump)

    def test_plain_install_qemu_forwards_host_sendkey_to_monitor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            calls = root / "calls.log"
            monitor = root / "monitor.sock"
            monitor.touch()
            (root / "ohio").mkdir()
            (root / "ohio" / "bootloader").write_text("systemd\n", encoding="utf-8")

            # Fake sshpass handles scp and ssh commands for plain-install-qemu.sh.
            sshpass_stub = bindir / "sshpass"
            sshpass_stub.write_text(
                f"""#!/usr/bin/env bash
if [[ " $* " == *" scp "* ]]; then
    for last; do :; done
    if [[ "$last" == *"output/"* ]]; then
        if [[ "$last" == *debug.log ]]; then
            printf '%s\\n' \\
                'Live media: using bootc image ghcr.io/tuna-os/ohio:testing' \\
                'Generated fisherman recipe: disk=/dev/vda, image=ghcr.io/tuna-os/ohio:testing, encryption=none' \\
                'Installation complete!' > "$last"
        else
            : > "$last"
        fi
    fi
    exit 0
fi
cmd="${{@: -1}}"
case "$cmd" in
    *"media-input.json"*)
        printf '{{"image":"ghcr.io/tuna-os/ohio:testing","targetImgref":"ghcr.io/tuna-os/ohio:testing"}}\\n'
        ;;
    *"gui-install-guest.py"*)
        echo "[gui-install] Stage: welcome"
        echo "[gui-install] Requesting host sendkey: ret"
        echo "[gui-install] Requesting host screendump"
        exit "${{FAKE_GUI_RC:-0}}"
        ;;
esac
exit 0
""",
                encoding="utf-8",
            )
            sshpass_stub.chmod(0o755)

            socat_stub = bindir / "socat"
            socat_stub.write_text(
                f"""#!/usr/bin/env bash
read -r line
printf '%s\\n' "$line" >> "{calls}"
""",
                encoding="utf-8",
            )
            socat_stub.chmod(0o755)

            sleep_stub = bindir / "sleep"
            sleep_stub.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            sleep_stub.chmod(0o755)

            env = dict(
                os.environ,
                PATH=f"{bindir}:{os.environ['PATH']}",
                GUI_INSTALL="1",
                GUI_ATSPI_LOG=str(root / "output" / "atspi.log"),
                GUI_INSTALLER_LOG=str(root / "output" / "debug.log"),
            )
            res = subprocess.run(
                ["bash", str(ROOT / "scripts" / "plain-install-qemu.sh"), str(root / "ohio"), "2222", str(monitor)],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
            recorded = calls.read_text(encoding="utf-8").splitlines()
            self.assertIn("sendkey ret", recorded)
            self.assertIn(
                f"screendump {root}/output/gui-installer-screen.png -f png", recorded
            )

            # Non-zero exit from gui-install-guest.py must not be masked by the pipe.
            env_fail = dict(env, FAKE_GUI_RC="7")
            res_fail = subprocess.run(
                ["bash", str(ROOT / "scripts" / "plain-install-qemu.sh"), str(root / "ohio"), "2222", str(monitor)],
                cwd=root,
                env=env_fail,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_fail.returncode, 7, msg=res_fail.stdout + res_fail.stderr)

    def test_welcome_that_never_advances_logs_focus_and_asks_for_one_screendump(self):
        # Run 52647148830: every method was tried, the page never changed, and
        # the tree dumps could not tell a covered or unfocused window apart from
        # a Return that never arrived.
        installer = self._welcome_window()
        other = FakeNode(
            "Other window",
            FakeAtspi.Role.FRAME,
            states=("visible", "showing", "active"),
        )
        desktop = FakeNode(
            children=[
                FakeNode("bootc-installer", children=[installer]),
                FakeNode("other-app", children=[other]),
            ]
        )

        class DesktopAtspi(FakeAtspi):
            key_events: list = []

            @staticmethod
            def get_desktop(_index):
                return desktop

        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            log = Path(tmp) / "atspi.log"
            with self.assertRaisesRegex(RuntimeError, "stalled"):
                self.drv.drive_wizard(
                    get_window=lambda: installer,
                    atspi=DesktopAtspi,
                    fullname="Test",
                    username="tester",
                    password="tester",
                    expected_image="ghcr.io/tuna-os/ohio:stable",
                    poll_interval=0.01,
                    timeout=60.0,
                    stall_timeout=0.5,
                    welcome_settle=0.01,
                    atspi_log=str(log),
                )
            dump = log.read_text(encoding="utf-8")
        self.assertRegex(dump, r"=== welcome before keyboard \(t=[0-9:]+\) ===\nfocused=none")
        self.assertIn("window 'other-app' 'Other window' states=active,showing,visible", dump)
        self.assertEqual(out.getvalue().count("[gui-install] Requesting host screendump"), 1)
        # Bounded: a stall must not fill the log with one report per attempt.
        self.assertEqual(dump.count("welcome before "), 9)

    def test_stall_raises_with_tree_dump_before_overall_timeout(self):
        win = self._welcome_window()
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "atspi.log"
            started = time.monotonic()
            with self.assertRaisesRegex(RuntimeError, "stalled") as ctx:
                self.drv.drive_wizard(
                    get_window=lambda: win,
                    atspi=FakeAtspi,
                    fullname="Test",
                    username="tester",
                    password="tester",
                    expected_image="ghcr.io/tuna-os/ohio:stable",
                    poll_interval=0.01,
                    timeout=60.0,
                    stall_timeout=0.2,
                    welcome_settle=0.05,
                    atspi_log=str(log),
                )
            self.assertLess(time.monotonic() - started, 10.0)
            self.assertIn("Install Installs to your internal disk", str(ctx.exception))
            self.assertIn("stall in stage welcome", log.read_text(encoding="utf-8"))

    def _drive_radio_page(
        self,
        header,
        titles,
        *,
        grab_focus_works,
        next_always=False,
        collapsed=False,
        filter_works=True,
        start_focus="entry",
        stall_timeout=1.0,
        welcome_settle=0.0,
    ):
        """Drive a page shaped like the pinned installer's keyboard page.

        Each row is a list item holding a radio button, neither with AT-SPI
        actions. Only a real key (host sendkey) on the focused row toggles it;
        selecting the list item does not. The search applies only when a key
        is released in the focused search entry: setting the text does nothing.

        With collapsed=True the page is shaped like the timezone page: the
        rows sit under a collapsed country expander, whose zero-height
        revealer hides them until a search expands it.
        """
        state = {"page": "choice", "query": "", "filter": "", "expanded": not collapsed,
                 "focus": start_focus, "checked": None, "at_next": None, "sendkeys": []}
        base = ("visible", "showing", "enabled", "sensitive")

        class BrokenKeyAtspi(FakeAtspi):
            @classmethod
            def generate_keyboard_event(cls, keyval, keystring, synth_type):
                return False

        def focused(key):
            return base + (("focused",) if state["focus"] == key else ())

        def focus_on(key):
            if not grab_focus_works:
                return {"focus_error": RuntimeError("atspi_error")}
            return {"on_focus": lambda: state.__setitem__("focus", key)}

        def words(text):
            return re.sub(r"[^a-z0-9 ]", "", text.lower())

        def shown():
            return [t for t in titles if words(state["filter"]) in words(t)]

        def row(i, title):
            radio = FakeNode(
                title,
                FakeAtspi.Role.RADIO_BUTTON,
                states=focused(("radio", i)) + (("checked",) if state["checked"] == title else ()),
                **focus_on(("radio", i)),
            )
            return FakeNode(title, FakeAtspi.Role.LIST_ITEM, states=focused(("row", i)), children=[radio])

        def next_page():
            state["at_next"] = state["checked"]
            state["page"] = "done"

        def make_page():
            if state["page"] == "done":
                return self._window_with_pages(
                    [FakeNode("Finished!", FakeAtspi.Role.LABEL)], next_sensitive=False
                )
            entry = FakeNode(
                "", FakeAtspi.Role.ENTRY, states=focused("entry"), editable=True,
                text_value=state["query"],
                on_text=lambda val: state.__setitem__("query", val),
                **focus_on("entry"),
            )
            rows = FakeNode(
                "", FakeAtspi.Role.LIST,
                children=[row(i, t) for i, t in enumerate(shown())],
                on_select_child=lambda _idx, _child: None,
            )
            if collapsed:
                revealer = FakeNode(
                    "",
                    extents=FakeExtents(height=30 if state["expanded"] else 0),
                    children=[rows],
                )
                rows = FakeNode(
                    "", FakeAtspi.Role.LIST,
                    children=[FakeNode("United States", FakeAtspi.Role.LIST_ITEM, children=[revealer])],
                )
            return self._window_with_pages(
                [FakeNode(header, FakeAtspi.Role.LABEL), entry, rows],
                next_sensitive=next_always or state["checked"] is not None,
                on_next=next_page,
            )

        class HostWatcher(io.StringIO):
            seen = 0

            def write(self, s):
                n = super().write(s)
                lines = self.getvalue().splitlines()
                for line in lines[self.seen:]:
                    if not line.startswith("[gui-install] Requesting host sendkey: "):
                        continue
                    key = line.split(": ", 1)[1]
                    state["sendkeys"].append(key)
                    focus = state["focus"]
                    if focus == "entry" and filter_works and key == "shift":
                        state["filter"] = state["query"]
                        state["expanded"] = bool(state["query"]) or not collapsed
                    elif key == "tab" and focus == "entry":
                        state["focus"] = ("row", 0)
                    elif key == "tab" and focus == "back":
                        state["focus"] = "entry"
                    elif key == "down" and focus[0] == "row":
                        state["focus"] = ("row", min(focus[1] + 1, len(shown()) - 1))
                    elif key == "ret" and focus[0] in ("row", "radio"):
                        state["checked"] = shown()[focus[1]]
                self.seen = len(lines)
                return n

        with contextlib.redirect_stdout(HostWatcher()):
            outcome = self.drv.drive_wizard(
                get_window=make_page,
                atspi=BrokenKeyAtspi,
                fullname="Test",
                username="tester",
                password="tester",
                expected_image="ghcr.io/tuna-os/ohio:stable",
                poll_interval=0.0,
                timeout=15.0,
                stall_timeout=stall_timeout,
                welcome_settle=welcome_settle,
            )
        self.assertTrue(outcome["finished"])
        return state

    def test_keyboard_page_toggles_focused_check_button_then_presses_next(self):
        state = self._drive_radio_page(
            "Keyboard Layout",
            ["English (US)", "English (US, euro on 5)"],
            grab_focus_works=True,
        )
        self.assertEqual(state["at_next"], "English (US)")
        self.assertEqual(state["sendkeys"], ["shift", "ret"])
        self.assertEqual(state["filter"], "English (US)")

    def test_keyboard_page_walks_to_exact_title_when_grab_focus_fails(self):
        # "Russian" and "English (US, euro on 5)" both contain "us"; the
        # search drops the first once a key is released in the entry.
        state = self._drive_radio_page(
            "Keyboard Layout",
            ["Russian", "English (US, euro on 5)", "English (US)"],
            grab_focus_works=False,
        )
        self.assertEqual(state["at_next"], "English (US)")
        self.assertEqual(state["sendkeys"], ["shift", "tab", "down", "ret"])

    def test_keyboard_page_tabs_to_the_search_entry_when_grab_focus_fails(self):
        state = self._drive_radio_page(
            "Keyboard Layout",
            ["Russian", "English (US)"],
            grab_focus_works=False,
            start_focus="back",
        )
        self.assertEqual(state["at_next"], "English (US)")
        self.assertEqual(state["sendkeys"], ["tab", "shift", "tab", "ret"])

    def test_keyboard_page_walks_a_long_unfiltered_list_within_the_stall_timeout(self):
        # Walking keys must not wait welcome_settle each: the full layout list
        # would outlast the stall timeout.
        self.drv.WALK_KEY_INTERVAL = 0.0
        state = self._drive_radio_page(
            "Keyboard Layout",
            [f"Layout {i}" for i in range(40)] + ["English (US)"],
            grab_focus_works=False,
            filter_works=False,
            welcome_settle=0.2,
            stall_timeout=4.0,
        )
        self.assertEqual(state["at_next"], "English (US)")
        self.assertEqual(state["sendkeys"].count("down"), 40)

    def test_choice_page_never_sends_ret_when_exit_button_is_focused(self):
        state = {"exited": False, "sendkeys": []}

        class BrokenKeyAtspi(FakeAtspi):
            @classmethod
            def generate_keyboard_event(cls, keyval, keystring, synth_type):
                return False

        def make_page():
            exit_btn = FakeNode(
                "Exit Installer",
                FakeAtspi.Role.PUSH_BUTTON,
                states=("visible", "showing", "enabled", "sensitive", "focused"),
                on_activate=lambda: state.__setitem__("exited", True),
            )
            radio = FakeNode(
                "English (US)", FakeAtspi.Role.RADIO_BUTTON, focus_error=RuntimeError("atspi_error")
            )
            row = FakeNode("English (US)", FakeAtspi.Role.LIST_ITEM, children=[radio])
            return self._window_with_pages(
                [
                    FakeNode("Keyboard Layout", FakeAtspi.Role.LABEL),
                    FakeNode("", FakeAtspi.Role.LIST, children=[row]),
                    exit_btn,
                ],
                next_sensitive=False,
            )

        class HostWatcher(io.StringIO):
            def __init__(self):
                super().__init__()
                self._seen = 0

            def write(self, s):
                n = super().write(s)
                lines = self.getvalue().splitlines()
                for line in lines[self._seen:]:
                    if line.startswith("[gui-install] Requesting host sendkey: "):
                        key = line.split(": ", 1)[1]
                        state["sendkeys"].append(key)
                        if key == "ret":
                            state["exited"] = True
                self._seen = len(lines)
                return n

        buf = HostWatcher()
        with contextlib.redirect_stdout(buf):
            with self.assertRaisesRegex(RuntimeError, "stalled"):
                self.drv.drive_wizard(
                    get_window=make_page,
                    atspi=BrokenKeyAtspi,
                    fullname="Test",
                    username="tester",
                    password="tester",
                    expected_image="ghcr.io/tuna-os/ohio:stable",
                    poll_interval=0.01,
                    timeout=5.0,
                    stall_timeout=0.15,
                    welcome_settle=0.02,
                )
        self.assertFalse(state["exited"])
        self.assertNotIn("ret", state["sendkeys"])
        self.assertIn("tab", state["sendkeys"])

    def test_timezone_page_expands_the_country_and_checks_a_row_before_next(self):
        state = self._drive_radio_page(
            "Date & Time",
            ["Newark", "New York"],
            grab_focus_works=True,
            next_always=True,
            collapsed=True,
        )
        self.assertEqual(state["at_next"], "New York")
        self.assertEqual(state["sendkeys"], ["shift", "ret"])

    def test_timezone_page_keeps_the_image_zone_when_no_row_ever_shows(self):
        # The installer allows Next with no row selected.
        state = self._drive_radio_page(
            "Date & Time",
            ["New York"],
            grab_focus_works=True,
            next_always=True,
            collapsed=True,
            filter_works=False,
        )
        self.assertEqual(state["at_next"], None)
        self.assertEqual(state["page"], "done")

    def test_is_showing_prunes_off_viewport_list_items_when_win_h_given(self):
        in_view = FakeNode(
            "In View",
            FakeAtspi.Role.LIST_ITEM,
            extents=FakeExtents(40, 100, 400, 40),
        )
        off_view = FakeNode(
            "Off View",
            FakeAtspi.Role.LIST_ITEM,
            extents=FakeExtents(40, 900, 400, 40),
            children=[FakeNode("Hidden Label", FakeAtspi.Role.LABEL)],
        )
        win = self._window_with_pages([in_view, off_view])
        shown = list(self.drv.iter_showing(win, FakeAtspi, 900, win_h=680))
        self.assertIn(in_view, shown)
        self.assertNotIn(off_view, shown)

    def test_gui_install_proof_job_token_is_read_only(self):
        # It only checks out, builds, pulls from GHCR and uploads artifacts, so
        # it must not inherit the workflow's write scopes (issue #569). The
        # pulls need no packages scope: the plain caller grants none.
        e2e_yml = (WORKFLOWS / "test-plain-install.yml").read_text(encoding="utf-8")
        proof = e2e_yml.split("\n  gui-install-proof:\n", 1)[1]
        proof = re.split(r"\n  [a-z0-9-]+:\n", proof)[0]
        block = re.search(r"\n    permissions:\n((?:      .*\n)+)", proof)
        self.assertIsNotNone(block, "gui-install-proof has no permissions block of its own")
        self.assertEqual(block.group(1).split("\n")[:-1], ["      contents: read"])

    def test_gui_install_proof_gates_stable_promotion(self):
        plain_yml = (WORKFLOWS / "test-plain-install.yml").read_text(encoding="utf-8")
        header, jobs = plain_yml.split("\njobs:\n", 1)
        blocks = re.split(r"\n(?=  [a-z][a-z0-9-]*:\n)", "\n" + jobs)
        by_name = {b.strip().split(":", 1)[0]: b for b in blocks if b.strip()}

        concurrency_match = re.search(
            r"^concurrency:\n((?:  .*\n)+)", header, re.MULTILINE
        )
        self.assertIsNotNone(concurrency_match)
        group_match = re.search(
            r"^\s+group:\s*(.+)$", concurrency_match.group(1), re.MULTILINE
        )
        self.assertIsNotNone(group_match)
        group_expr = group_match.group(1).strip()
        self.assertIn("${{ github.event_name }}", group_expr)
        self.assertIn("${{ inputs.gui_install_proof }}", group_expr)
        self.assertEqual(
            group_expr,
            "plain-e2e-${{ github.ref }}-${{ inputs.payload_ref }}-${{ github.event_name }}-${{ inputs.gui_install_proof }}",
        )

        proof = by_name["gui-install-proof"]
        proof_non_comment = "\n".join(
            line for line in proof.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertIn("GUI_INSTALL=1", proof)
        self.assertIn("name: GUI install proof", proof)
        self.assertIn(
            "\n    if: inputs.gui_install_proof\n",
            proof_non_comment,
        )
        self.assertNotIn("continue-on-error", proof_non_comment)
        # A promotion tests the candidate commit, as plain-e2e does.
        checkout = proof.split("- name: Checkout", 1)[1].split("- name:", 1)[0]
        self.assertIn("ref: ${{ inputs.candidate_sha }}", checkout)
        self.assertIn("name: gui-install-proof-stable", proof)
        self.assertIn("output/gui-installer-debug.log", proof)
        self.assertIn("output/gui-installer-atspi.log", proof)
        # The screendump is written by the daemonized root QEMU (umask 027):
        # unreadable to the upload unless chmod'ed, on its own line so neither
        # missing path hides the other.
        readable = proof.split("- name: Make logs readable", 1)[1].split("- name:", 1)[0]
        self.assertIn("if: always()", readable)
        for path in ("/tmp/ohio-qemu-plain-*.log", "output/gui-installer-screen.png"):
            self.assertRegex(
                readable,
                rf"(?m)^ +sudo chmod a\+r {re.escape(path)} 2>/dev/null \|\| true$",
            )
        # Both a dispatch and a caller can ask for it; off unless asked.
        for trigger, following in (("workflow_call", "workflow_dispatch"), ("workflow_dispatch", "schedule")):
            block = header.split(f"\n  {trigger}:\n", 1)[1].split(f"\n  {following}:\n", 1)[0]
            self.assertRegex(
                block,
                r"\n      gui_install_proof:\n(?:        .*\n)*?        type: boolean\n        default: false",
            )

        # The required gate still calls fisherman directly.
        self.assertNotIn("GUI_INSTALL", by_name["plain-e2e"])
        self.assertEqual(plain_yml.count("GUI_INSTALL=1"), 1)

        promote_yml = (WORKFLOWS / "promote-stable.yml").read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/workflows/test-plain-install.yml", promote_yml)
        self.assertIn("needs: [candidate, iso, iso-nvidia, plain, plain-nvidia, luks, luks-nvidia]", promote_yml)
        promote_jobs = re.split(r"\n(?=  [a-z][a-z0-9-]*:\n)", promote_yml.split("\njobs:\n", 1)[1])
        gates = {b.strip().split(":", 1)[0]: b for b in promote_jobs if b.strip()}
        # The amd64 plain gate alone asks for the proof, and a failure blocks.
        self.assertIn("gui_install_proof: true", gates["plain"])
        self.assertEqual(promote_yml.count("gui_install_proof"), 1)
        self.assertNotIn("continue-on-error", gates["plain"])

        plain_sh = (ROOT / "scripts" / "plain-install-qemu.sh").read_text(encoding="utf-8")
        self.assertIn("GUI_INSTALL", plain_sh)
        self.assertIn("gui-install-guest.py", plain_sh)

    def _run_unclicked_return_report(self, atspi_log):
        """Run the workflow's report step as Actions does, against a log."""
        e2e_yml = (WORKFLOWS / "test-plain-install.yml").read_text(encoding="utf-8")
        proof = e2e_yml.split("\n  gui-install-proof:\n", 1)[1]
        proof = re.split(r"\n  [a-z0-9-]+:\n", proof)[0]
        names = re.findall(r"(?m)^      - name: (.+)$", proof)
        after = names.index("Install through the installer GUI") + 1
        self.assertEqual(names[after], "Report unclicked Return on the welcome screen")
        step = proof.split(f"- name: {names[after]}\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("if: always()", step)
        self.assertNotIn("${{", step)
        script = textwrap.dedent(step.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as tmp:
            if atspi_log is not None:
                log = Path(tmp) / "output" / "gui-installer-atspi.log"
                log.parent.mkdir()
                log.write_bytes(atspi_log)
            summary = Path(tmp) / "summary.md"
            run = subprocess.run(
                ["bash", "-e", "-c", script],
                cwd=tmp,
                env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            return run.stdout, summary.read_text(encoding="utf-8")

    def test_gui_install_proof_reports_the_unclicked_return(self):
        out, summary = self._run_unclicked_return_report(
            b"welcome unclicked Return: did not advance (old)\n\xff\x00\n"
            b"welcome unclicked Return: advanced (focused=100% $(false) %s)\n"
            b"=== stage language ===\n"
        )
        line = "welcome unclicked Return: advanced (focused=100% $(false) %s)"
        self.assertIn(f"    {line}\n", summary)
        self.assertNotIn("did not advance", summary)
        # "%" is escaped in workflow command data.
        self.assertEqual(out, f"::notice::{line.replace('%', '%25')}\n")

    def test_gui_install_proof_report_without_a_result_does_not_fail(self):
        for log in (None, b"=== stage welcome ===\n"):
            with self.subTest(log=log):
                out, summary = self._run_unclicked_return_report(log)
                self.assertIn("no result was recorded", summary)
                self.assertRegex(out, r"^::notice::.*no result was recorded\n$")


# Just enough of the account tools to run configure-live.sh's live-home code
# under a scratch root.
ACCOUNT_STUBS = r"""
set -eu
useradd() {
    local home="$ROOT/home/${!#}"
    while (($#)); do
        [[ $1 != --home-dir ]] || home=$2
        shift
    done
    command mkdir -p "$home"
    echo "$home" >"$ROOT/passwd-home"
}
usermod() {
    while (($#)); do
        [[ $1 != --home ]] || echo "$2" >"$ROOT/passwd-home"
        shift
    done
}
getent() { echo "liveuser:x:1000:1000::$(cat "$ROOT/passwd-home"):/bin/bash"; }
install() {
    local args=()
    while (($#)); do
        case $1 in
            -o | -g) shift 2 ;;
            *) args+=("$1"); shift ;;
        esac
    done
    command install "${args[@]}"
}
id() { :; }
passwd() { :; }
chown() { :; }
"""


class LiveHomeSurvivesBootTest(unittest.TestCase):
    """The GUI proof's Welcome stall (issue #523): a keyring prompt and Initial
    Setup covered the installer, because the live user's stamps and unit masks
    sat under /home, which home.mount hides at boot."""

    def test_stamps_and_masks_are_visible_after_home_mount(self):
        mount = (ROOT / "files" / "bindmounts" / "home.mount").read_text(encoding="utf-8")
        self.assertIn("What=/var/home\n", mount)
        self.assertIn("Where=/home\n", mount)

        script = (ROOT / "ohio" / "src" / "configure-live.sh").read_text(encoding="utf-8")

        def section(start: str, end: str) -> str:
            return start + script.split(start, 1)[1].split(end, 1)[0]

        body = section("LIVE_USER=liveuser", "# Access to DRM devices") + section(
            "# GNOME Initial Setup's per-user", "# \u2500\u2500 No lock screen"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "home").mkdir()
            (root / "var" / "home").mkdir(parents=True)
            body = re.sub(r"(?<![\w}])/(var/home|home)\b", lambda m: f"{root}/{m[1]}", body)
            subprocess.run(
                ["bash", "-c", f"ROOT={shlex.quote(tmp)}\n{ACCOUNT_STUBS}\n{body}"],
                check=True,
                capture_output=True,
                text=True,
            )

            # The booted system: /var/home is bound over /home.
            passwd_home = Path((root / "passwd-home").read_text(encoding="utf-8").strip())
            relative = passwd_home.relative_to(root)
            if relative.parts[0] == "home":
                relative = Path("var") / relative
            config = root / relative / ".config"
            for stamp in (
                "gnome-initial-setup-done",
                "gnome-initial-setup-ai-assistant-done",
                "gnome-initial-setup-online-accounts-done",
            ):
                self.assertTrue((config / stamp).is_file(), f"{stamp} is hidden at boot")
            for unit in ("oo7-daemon.service", "oo7-portal.service"):
                mask = config / "systemd" / "user" / unit
                self.assertTrue(mask.is_symlink(), f"{unit} is not masked at boot")
                self.assertEqual(os.readlink(mask), "/dev/null")


if __name__ == "__main__":
    unittest.main()
