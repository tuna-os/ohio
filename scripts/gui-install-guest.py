#!/usr/bin/env python3
"""Drive the autostarted org.bootcinstaller.Installer GUI over AT-SPI.

Runs inside the live QEMU guest as liveuser over SSH. Verifies the installer
picks Ohio's catalog configuration (btrfs, not XFS, with the embedded Ohio
image), drives a plain install with the requested user account, and waits for
the Done page ("Ohio is installed") without clicking Restart now so the caller can patch
serial console args and prepare desktop proofs before shutting down.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable


INSTALLER_UNIT = "ohio-live-installer.service"
APP_NAME_TOKENS = ("bootcinstaller", "bootc-installer", "bootc installer")


def ensure_session_env() -> None:
    uid = os.getuid()
    os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    os.environ.setdefault(
        "DBUS_SESSION_BUS_ADDRESS",
        f"unix:path={os.environ['XDG_RUNTIME_DIR']}/bus",
    )


def _run_user(args: list[str], *, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, check=check)


def enable_accessibility() -> None:
    _run_user(
        ["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"]
    )
    _run_user(
        [
            "gdbus",
            "call",
            "--session",
            "--dest",
            "org.a11y.Bus",
            "--object-path",
            "/org/a11y/bus",
            "--method",
            "org.freedesktop.DBus.Properties.Set",
            "org.a11y.Status",
            "IsEnabled",
            "<true>",
        ]
    )


def wait_for_unit_active(unit: str, timeout: float = 60.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        res = _run_user(["systemctl", "--user", "is-active", unit])
        if res.stdout.strip() == "active":
            return
        time.sleep(1.0)
    status = _run_user(["systemctl", "--user", "status", "--no-pager", unit])
    raise RuntimeError(f"{unit} did not become active within {timeout}s:\n{status.stdout}{status.stderr}")


def find_installer_window(atspi):
    desktop = atspi.get_desktop(0)
    for i in range(desktop.get_child_count()):
        app = desktop.get_child_at_index(i)
        if app is None:
            continue
        app_name = (app.get_name() or "").lower()
        if not any(tok in app_name for tok in APP_NAME_TOKENS):
            continue
        for j in range(app.get_child_count()):
            child = app.get_child_at_index(j)
            if child is None:
                continue
            role = child.get_role()
            if role in (atspi.Role.FRAME, atspi.Role.WINDOW, atspi.Role.DIALOG):
                return child
    return None


def connect_installer_window(atspi, timeout: float = 60.0):
    wait_for_unit_active(INSTALLER_UNIT, timeout=min(timeout, 60.0))
    # Dismiss any first-login helper so screenshots show the installer clearly.
    _run_user(["systemctl", "--user", "stop", "tuna-initial-setup.service"])
    enable_accessibility()

    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        win = find_installer_window(atspi)
        if win is not None:
            return win
        time.sleep(1.0)

    print("[gui-install] Restarting ohio-live-installer.service with GTK_A11Y=atspi...", flush=True)
    _run_user(["systemctl", "--user", "set-environment", "GTK_A11Y=atspi"])
    _run_user(["systemctl", "--user", "restart", INSTALLER_UNIT], check=True)
    wait_for_unit_active(INSTALLER_UNIT, timeout=30.0)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        win = find_installer_window(atspi)
        if win is not None:
            return win
        time.sleep(1.0)
    raise RuntimeError("org.bootcinstaller.Installer window never appeared on AT-SPI")


def _window_bounds(win, atspi) -> tuple[int, int]:
    comp = win.get_component_iface()
    if comp is not None:
        ext = comp.get_extents(atspi.CoordType.WINDOW)
        if ext.width > 0 and ext.height > 0:
            return ext.width, ext.height
    return 900, 680


def is_showing(
    node,
    atspi,
    win_w: int,
    *,
    require_showing: bool = True,
    win_h: int | None = None,
) -> bool:
    states = node.get_state_set()
    if not states.contains(atspi.StateType.VISIBLE):
        return False
    if require_showing and not states.contains(atspi.StateType.SHOWING):
        return False
    comp = node.get_component_iface()
    if comp is not None:
        ext = comp.get_extents(atspi.CoordType.WINDOW)
        if ext.width <= 0 or ext.height <= 0:
            return False
        if ext.x + ext.width <= 0 or ext.x >= win_w:
            return False
        if (
            require_showing
            and win_h is not None
            and win_h > 0
            and node.get_role() == atspi.Role.LIST_ITEM
            and (ext.y + ext.height <= 0 or ext.y >= win_h)
        ):
            return False
    return True


def is_sensitive(node, atspi) -> bool:
    return node.get_state_set().contains(atspi.StateType.SENSITIVE)


def is_checked(node, atspi) -> bool:
    states = node.get_state_set()
    return states.contains(atspi.StateType.CHECKED) or states.contains(atspi.StateType.ACTIVE)


def node_own_text(node) -> str:
    parts = []
    name = (node.get_name() or "").strip()
    if name:
        parts.append(name)
    desc = (node.get_description() or "").strip()
    if desc:
        parts.append(desc)
    text_iface = node.get_text_iface()
    if text_iface is not None:
        try:
            count = text_iface.get_character_count()
            if count > 0:
                val = (text_iface.get_text(0, count) or "").strip()
                if val:
                    parts.append(val)
        except Exception:
            pass
    return " ".join(parts)


def iter_showing(
    root,
    atspi,
    win_w: int,
    *,
    require_showing: bool = True,
    win_h: int | None = None,
):
    stack = [root]
    while stack:
        node = stack.pop()
        if node is None:
            continue
        if node is not root and not is_showing(
            node, atspi, win_w, require_showing=require_showing, win_h=win_h
        ):
            continue
        yield node
        count = node.get_child_count()
        for idx in range(count - 1, -1, -1):
            stack.append(node.get_child_at_index(idx))


def collect_texts(
    root,
    atspi,
    win_w: int,
    *,
    require_showing: bool = True,
    win_h: int | None = None,
) -> list[str]:
    texts = []
    for node in iter_showing(root, atspi, win_w, require_showing=require_showing, win_h=win_h):
        txt = node_own_text(node)
        if txt:
            texts.append(txt)
    return texts


def subtree_text(node) -> str:
    parts = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur is None:
            continue
        txt = node_own_text(cur)
        if txt:
            parts.append(txt)
        for idx in range(cur.get_child_count() - 1, -1, -1):
            stack.append(cur.get_child_at_index(idx))
    return " ".join(parts)


def activate(node) -> bool:
    action = node.get_action_iface()
    if action is None or action.get_n_actions() <= 0:
        return False
    preferred = ("click", "activate", "press")
    for want in preferred:
        for i in range(action.get_n_actions()):
            if (action.get_action_name(i) or "").lower() == want:
                return bool(action.do_action(i))
    return bool(action.do_action(0))


def find_editable(node):
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur is None:
            continue
        ed = cur.get_editable_text_iface()
        if ed is not None:
            return ed
        for idx in range(cur.get_child_count() - 1, -1, -1):
            stack.append(cur.get_child_at_index(idx))
    return None


def set_entry_text(node, value: str) -> bool:
    ed = find_editable(node)
    if ed is None:
        return False
    return bool(ed.set_text_contents(value))


def find_button(
    root,
    atspi,
    win_w: int,
    label: str,
    *,
    require_sensitive: bool = False,
    win_h: int | None = None,
):
    want = label.lower()
    for node in iter_showing(root, atspi, win_w, win_h=win_h):
        if node.get_role() != atspi.Role.PUSH_BUTTON:
            continue
        name = (node.get_name() or "").strip().lower()
        desc = (node.get_description() or "").strip().lower()
        if name == want or (not name and desc == want):
            if not require_sensitive or is_sensitive(node, atspi):
                return node
    return None


def find_entry_by_title(
    root,
    atspi,
    win_w: int,
    title: str,
    *,
    win_h: int | None = None,
):
    want = title.lower()
    for node in iter_showing(root, atspi, win_w, win_h=win_h):
        name = (node.get_name() or "").strip().lower()
        if name == want and find_editable(node) is not None:
            return node
    return None


def find_search_entry(root, atspi, win_w: int, *, win_h: int | None = None):
    entry_role = getattr(atspi.Role, "ENTRY", None)
    if entry_role is None:
        return None
    for node in iter_showing(root, atspi, win_w, win_h=win_h):
        if node.get_role() == entry_role and is_sensitive(node, atspi):
            if find_editable(node) is not None:
                return node
    return None


def find_focused_node(root, atspi, win_w: int, *, win_h: int | None = None):
    focused_state = getattr(atspi.StateType, "FOCUSED", None)
    if focused_state is None:
        return None
    for node in iter_showing(root, atspi, win_w, win_h=win_h):
        if node.get_state_set().contains(focused_state):
            return node
    return None


def _has_action(node) -> bool:
    action = node.get_action_iface()
    return action is not None and action.get_n_actions() > 0


def _is_ignored_choice_text(txt: str) -> bool:
    return txt.startswith("test your keyboard") or txt.startswith("power off")


def find_choice_row(
    root,
    atspi,
    win_w: int,
    preferred_tokens: tuple[str, ...],
    *,
    win_h: int | None = None,
):
    def _collect(require_showing: bool) -> list[tuple[object, str]]:
        items: list[tuple[object, str]] = []
        for node in iter_showing(
            root,
            atspi,
            win_w,
            require_showing=require_showing,
            win_h=win_h if require_showing else None,
        ):
            role = node.get_role()
            if role in (atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX):
                if node.get_action_iface() is not None:
                    txt = subtree_text(node).strip().lower()
                    if not _is_ignored_choice_text(txt):
                        items.append((node, txt))
            elif role == atspi.Role.LIST_ITEM:
                txt = (node_own_text(node) or subtree_text(node)).strip().lower()
                if txt and not _is_ignored_choice_text(txt):
                    items.append((node, txt))
        return items

    def _pick(items: list[tuple[object, str]], *, allow_fallback: bool):
        for token in preferred_tokens:
            tok = token.lower()
            for node, txt in items:
                if tok in txt:
                    return node
        if not allow_fallback:
            return None
        for node, _ in items:
            if node.get_role() in (atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX):
                return node
        return items[0][0] if items else None

    # Check the visible viewport first to avoid walking hundreds of off-screen rows.
    viewport_items = _collect(require_showing=True)
    picked = _pick(viewport_items, allow_fallback=False)
    if picked is not None:
        return picked
    # List rows scrolled below a GtkScrolledWindow viewport keep VISIBLE and
    # horizontal page bounds (0 <= x < win_w) even when SHOWING is unset.
    all_items = _collect(require_showing=False)
    return _pick(all_items, allow_fallback=True)


def activate_choice_row(root, choice, atspi) -> bool:
    if activate(choice):
        return True
    interactive_roles = tuple(
        r
        for r in (
            atspi.Role.RADIO_BUTTON,
            atspi.Role.CHECK_BOX,
            atspi.Role.TOGGLE_BUTTON,
            atspi.Role.PUSH_BUTTON,
        )
        if r is not None
    )
    stack = [choice]
    while stack:
        cur = stack.pop()
        if cur is None:
            continue
        if cur is not choice and cur.get_role() in interactive_roles and _has_action(cur):
            if activate(cur):
                return True
        for idx in range(cur.get_child_count() - 1, -1, -1):
            stack.append(cur.get_child_at_index(idx))

    # GTK4 GtkListBox exposes Atspi.Selection on the parent LIST container.
    get_parent = getattr(choice, "get_parent", None)
    get_index = getattr(choice, "get_index_in_parent", None)
    if callable(get_parent) and callable(get_index):
        try:
            parent = get_parent()
            idx = get_index()
            sel = getattr(parent, "get_selection_iface", lambda: None)() if parent is not None else None
            if sel is not None and idx is not None and idx >= 0:
                if sel.select_child(idx):
                    return True
        except Exception:
            pass

    list_role = getattr(atspi.Role, "LIST", None)
    if root is not None and list_role is not None:
        stack = [root]
        while stack:
            cur = stack.pop()
            if cur is None:
                continue
            if cur.get_role() == list_role:
                sel = getattr(cur, "get_selection_iface", lambda: None)()
                if sel is not None:
                    for idx in range(cur.get_child_count()):
                        if cur.get_child_at_index(idx) is choice:
                            try:
                                if sel.select_child(idx):
                                    return True
                            except Exception:
                                pass
            for idx in range(cur.get_child_count() - 1, -1, -1):
                stack.append(cur.get_child_at_index(idx))
    return False


def find_check_row(root, atspi, win_w: int, wanted: Callable[[list[str]], bool]):
    """(list row, its CheckButton) for the first row whose texts are wanted.

    The texts are the lowercased own texts of the row and its descendants.
    """
    for row in iter_showing(root, atspi, win_w, require_showing=False):
        if row.get_role() != atspi.Role.LIST_ITEM:
            continue
        texts, check, stack = [], None, [row]
        while stack:
            cur = stack.pop()
            if cur is None:
                continue
            texts.append(node_own_text(cur).lower())
            if check is None and cur.get_role() in (atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX):
                check = cur
            stack.extend(cur.get_child_at_index(i) for i in range(cur.get_child_count()))
        if check is not None and wanted(texts):
            return row, check
    return None


RETURN_KEYVAL = 0xFF0D  # XK_Return
DUMP_MAX_NODES = 1500


def _state_names(node) -> list[str]:
    try:
        states = node.get_state_set().get_states()
    except Exception:
        return []
    return sorted(str(getattr(s, "value_nick", s)) for s in states)


def _action_names(node) -> list[str]:
    try:
        action = node.get_action_iface()
        if action is None:
            return []
        return [action.get_action_name(i) or "" for i in range(action.get_n_actions())]
    except Exception:
        return []


def _role_name(node) -> str:
    try:
        return str(node.get_role_name())
    except Exception:
        return str(node.get_role())


def dump_tree(root, max_nodes: int = DUMP_MAX_NODES) -> str:
    """Render the whole accessible tree: role, name, description, states, actions."""
    if root is None:
        return "(no installer window on AT-SPI)"
    lines: list[str] = []
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if node is None:
            continue
        if len(lines) >= max_nodes:
            lines.append(f"... truncated after {max_nodes} nodes")
            break
        try:
            lines.append(
                "{indent}[{role}] name={name!r} description={desc!r} states={states} actions={actions}".format(
                    indent="  " * depth,
                    role=_role_name(node),
                    name=node.get_name() or "",
                    desc=node.get_description() or "",
                    states=",".join(_state_names(node)),
                    actions=",".join(_action_names(node)),
                )
            )
            count = node.get_child_count()
        except Exception as exc:
            lines.append(f"{'  ' * depth}(unreadable node: {exc})")
            continue
        for idx in range(count - 1, -1, -1):
            stack.append((node.get_child_at_index(idx), depth + 1))
    return "\n".join(lines)


def write_dump(path: str | None, reason: str, root) -> str:
    """Append a tree dump under a heading to path (when set); return the dump."""
    dump = dump_tree(root)
    append_log(path, reason, dump)
    return dump


def focus_report(win, atspi, win_w: int, win_h: int) -> str:
    """One line per fact on who holds focus: the focused node and every window."""
    try:
        focused = find_focused_node(win, atspi, win_w, win_h=win_h)
        lines = [
            "focused="
            + ("none" if focused is None else f"[{_role_name(focused)}] {focused.get_name()!r}")
        ]
        desktop = atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            app = desktop.get_child_at_index(i)
            if app is None:
                continue
            for j in range(app.get_child_count()):
                child = app.get_child_at_index(j)
                if child is not None:
                    lines.append(
                        f"window {app.get_name()!r} {child.get_name()!r} "
                        f"states={','.join(_state_names(child))}"
                    )
    except Exception as exc:
        return f"(focus report failed: {exc})"
    return "\n".join(lines)


def append_log(path: str | None, heading: str, body: str) -> None:
    if not path:
        return
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"=== {heading} (t={time.strftime('%H:%M:%S')}) ===\n{body}\n\n")
    except OSError as exc:
        print(f"[gui-install] Cannot write {path}: {exc}", flush=True)


def send_return(atspi) -> bool:
    try:
        ok = bool(
            atspi.generate_keyboard_event(
                RETURN_KEYVAL, None, atspi.KeySynthType.PRESSRELEASE
            )
        )
    except Exception as exc:
        print(
            f"[gui-install] Warning: AT-SPI generate_keyboard_event failed: {exc}",
            flush=True,
        )
        return False
    if not ok:
        print(
            "[gui-install] Warning: AT-SPI generate_keyboard_event returned False",
            flush=True,
        )
    return ok


def focus_and_press_return(node, atspi) -> bool:
    comp = node.get_component_iface()
    if comp is None:
        return False
    try:
        comp.grab_focus()
    except Exception as exc:
        print(
            f"[gui-install] Warning: Component.grab_focus failed: {exc}",
            flush=True,
        )
    return send_return(atspi)


def verify_confirm_summary(summary_text: str, expected_image: str) -> None:
    lower = summary_text.lower()
    if "xfs" in lower:
        raise RuntimeError(
            f"Confirm page still offers XFS instead of Btrfs (catalog mismatch): {summary_text}"
        )
    if "btrfs" not in lower:
        raise RuntimeError(
            f"Confirm page does not show Btrfs filesystem: {summary_text}"
        )
    # Branding/image row displays either "Ohio" or the image ref slug.
    expected_slug = expected_image.rsplit("/", 1)[-1].split(":", 1)[0].split("@", 1)[0].lower()
    if "ohio" not in lower and (not expected_slug or expected_slug not in lower):
        raise RuntimeError(
            f"Confirm page does not show Ohio image ({expected_image}): {summary_text}"
        )


# The installer renames the confirm page's "Confirm installation" heading (to
# "Install Ohio") when it shows the page; the section title stays.
CONFIRM_MARKERS = ("confirm installation", "what the install changes")

CHOICE_PAGES = (
    (
        "language",
        ("select your language", "search languages"),
        "English (United States)",
        ("en_us.utf-8", "english (united states)", "english"),
    ),
    (
        "keyboard",
        ("keyboard layout", "search keyboard layouts"),
        "English (US)",
        ("english (us)",),
    ),
    (
        "timezone",
        ("date & time", "search timezones"),
        "New York",
        ("new york",),
    ),
)

# What the disk page says when it has no disk to offer.
NO_DISK_MARKERS = ("no disks detected", "no eligible disks", "could not detect disks")

# Pages whose rows are picked with a CheckButton. Their preferred tokens are
# exact row titles.
CHECK_ROW_STAGES = ("keyboard", "timezone")


def find_radio(root, atspi, win_w: int, titles: tuple[str, ...]):
    """The CheckButton of the row titled exactly like one of titles.

    Rows scrolled out of the viewport count; filtered-out rows do not.
    """
    wanted = [t.lower() for t in titles]
    found = {}
    for node in iter_showing(root, atspi, win_w, require_showing=False):
        if node.get_role() in (atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX):
            found.setdefault((node.get_name() or "").strip().lower(), node)
    return next((found[t] for t in wanted if t in found), None)


def _is_safe_to_activate_focused(
    focused,
    atspi,
    btn_next,
    preferred_tokens: tuple[str, ...],
) -> bool:
    if focused is None:
        return False
    role = focused.get_role()
    txt = (node_own_text(focused) or subtree_text(focused)).strip().lower()
    if btn_next is not None and role == atspi.Role.PUSH_BUTTON:
        name = (focused.get_name() or "").strip().lower()
        desc = (focused.get_description() or "").strip().lower()
        return name == "next" or (not name and desc == "next")
    if role in (atspi.Role.LIST_ITEM, atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX):
        if _is_ignored_choice_text(txt):
            return False
        return any(tok.lower() in txt for tok in preferred_tokens)
    return False


MAX_LIST_DOWNS = 300
# Pause after a key that only moves focus. At welcome_settle per key, a long
# list would outlast the stall timeout.
WALK_KEY_INTERVAL = 0.5
MAX_ENTRY_TABS = 15
MAX_TIMEZONE_SEARCHES = 3


def _grab_focus(node) -> bool:
    comp = node.get_component_iface()
    try:
        return comp is not None and bool(comp.grab_focus())
    except Exception as exc:
        print(f"[gui-install] Warning: Component.grab_focus failed: {exc}", flush=True)
        return False


def _holds_focus(node, atspi) -> bool:
    """True when node or a descendant of it reports keyboard focus."""
    focused_state = getattr(atspi.StateType, "FOCUSED", None)
    if focused_state is None:
        return False
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur is None:
            continue
        if cur.get_state_set().contains(focused_state):
            return True
        stack.extend(cur.get_child_at_index(i) for i in range(cur.get_child_count()))
    return False


def _is_walkable_list_row(focused, atspi) -> bool:
    """True when focus is on a plain list row the arrow keys can move off."""
    if focused is None or focused.get_role() != atspi.Role.LIST_ITEM:
        return False
    txt = (node_own_text(focused) or subtree_text(focused)).strip().lower()
    return bool(txt) and not _is_ignored_choice_text(txt)


def drive_wizard(
    *,
    get_window: Callable[[], object],
    atspi,
    fullname: str,
    username: str,
    password: str,
    expected_image: str,
    poll_interval: float = 0.5,
    timeout: float = 1800.0,
    stall_timeout: float = 300.0,
    welcome_settle: float = 3.0,
    atspi_log: str | None = None,
) -> dict:
    """Drive the wizard to Done.

    timeout bounds the whole run. stall_timeout bounds the time without a
    stage change, except while the install itself runs. On a stage change,
    a stall and a timeout the accessible tree is dumped to atspi_log.
    """
    start = time.monotonic()
    deadline = start + timeout
    last_stage = ""
    last_change = start
    cur_win = None
    user_filled = False
    confirmed = False
    welcome_tries = 0
    welcome_last_try: float | None = None
    # The one Return sent to the welcome page before anything else (#570).
    unclicked = {"seen": None, "sent": None, "focus": "", "done": False}
    modal_last_try: float | None = None
    row_pages: dict[str, dict] = {}
    choice_state = {
        "stage": "",
        "initial_next_tried": False,
        "searched": False,
        "cleared_search": False,
        "tries": 0,
        "tabs": 0,
        "downs": 0,
        "last_try": None,
        "activated": False,
        "grabbed": False,
        "wait": None,
        "released": False,
        "entry_grabbed": False,
        "entry_tabs": 0,
        "searches": 0,
    }

    def log_stage(stage: str) -> None:
        nonlocal last_stage, last_change
        if stage != last_stage:
            print(f"[gui-install] Stage: {stage}", flush=True)
            last_stage = stage
            last_change = time.monotonic()
            write_dump(atspi_log, f"stage {stage}", cur_win)

    def handle_choice_page(
        win,
        win_w: int,
        win_h: int,
        stage: str,
        search_query: str,
        preferred_tokens: tuple[str, ...],
    ) -> None:
        log_stage(stage)
        if choice_state["stage"] != stage:
            choice_state.update(
                {
                    "stage": stage,
                    "initial_next_tried": False,
                    "searched": False,
                    "cleared_search": False,
                    "tries": 0,
                    "tabs": 0,
                    "downs": 0,
                    "last_try": None,
                    "activated": False,
                    "grabbed": False,
                    "wait": None,
                    "released": False,
                    "entry_grabbed": False,
                    "entry_tabs": 0,
                    "searches": 0,
                }
            )
        if stage in CHECK_ROW_STAGES:
            handle_check_row_page(win, win_w, win_h, stage, search_query, preferred_tokens)
            return
        btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
        now = time.monotonic()
        if btn_next is not None and not choice_state["initial_next_tried"]:
            choice_state["initial_next_tried"] = True
            choice_state["last_try"] = now
            activate(btn_next)
            return

        last_try = choice_state["last_try"]
        if last_try is not None and now - last_try < welcome_settle:
            return

        if not choice_state["searched"]:
            entry = find_search_entry(win, atspi, win_w, win_h=win_h)
            if entry is not None and search_query.lower() not in node_own_text(entry).lower():
                set_entry_text(entry, search_query)
            choice_state["searched"] = True

        choice = find_choice_row(win, atspi, win_w, preferred_tokens, win_h=win_h)
        if choice is None and choice_state["searched"] and not choice_state["cleared_search"]:
            entry = find_search_entry(win, atspi, win_w, win_h=win_h)
            if entry is not None and node_own_text(entry):
                set_entry_text(entry, "")
            choice_state["cleared_search"] = True
            choice = find_choice_row(win, atspi, win_w, preferred_tokens, win_h=win_h)

        method = ("atspi", "keyboard", "host-sendkey")[min(choice_state["tries"], 2)]
        choice_state["last_try"] = now
        if method == "atspi":
            choice_state["tries"] = 1
            if btn_next is not None:
                activate(btn_next)
            if choice is not None:
                activate_choice_row(win, choice, atspi)
        elif method == "keyboard":
            choice_state["tries"] = 2
            target = btn_next if btn_next is not None else choice
            if target is not None:
                focus_and_press_return(target, atspi)
        else:
            focused = find_focused_node(win, atspi, win_w, win_h=win_h)
            if _is_safe_to_activate_focused(focused, atspi, btn_next, preferred_tokens):
                choice_state["tries"] = 0
                choice_state["tabs"] = 0
                choice_state["downs"] = 0
                print("[gui-install] Requesting host sendkey: ret", flush=True)
            elif _is_walkable_list_row(focused, atspi) and choice_state["downs"] < MAX_LIST_DOWNS:
                # Focus is on a list row that is not the wanted one (the search
                # filter did not apply, or tab entered the list at its first
                # row). Arrow keys stay inside the list, so walk it.
                choice_state["downs"] += 1
                print("[gui-install] Requesting host sendkey: down", flush=True)
            else:
                choice_state["tabs"] += 1
                choice_state["downs"] = 0
                if choice_state["tabs"] >= 15:
                    choice_state["tries"] = 0
                    choice_state["tabs"] = 0
                print("[gui-install] Requesting host sendkey: tab", flush=True)

    def handle_check_row_page(
        win,
        win_w: int,
        win_h: int,
        stage: str,
        search_query: str,
        titles: tuple[str, ...],
    ) -> None:
        """Check the wanted row, confirm it is checked, then press Next.

        GTK4 gives these rows and their CheckButtons no AT-SPI actions, and
        selecting the list row does not toggle the button, so the toggle is a
        real key on the focused row, sent by the host.

        The installer filters its rows only when a key is released in the
        search entry, so writing the text is followed by a host shift. The
        timezone rows sit in collapsed country rows that only that filter
        expands.
        """
        now = time.monotonic()
        last_try = choice_state["last_try"]
        wait = choice_state["wait"]
        if last_try is not None and now - last_try < (welcome_settle if wait is None else wait):
            return
        choice_state["last_try"] = now
        choice_state["wait"] = None

        def send_walk_key(key: str) -> None:
            choice_state["wait"] = min(welcome_settle, WALK_KEY_INTERVAL)
            print(f"[gui-install] Requesting host sendkey: {key}", flush=True)

        entry = find_search_entry(win, atspi, win_w, win_h=win_h)
        if entry is not None and not choice_state["searched"]:
            set_entry_text(entry, search_query)
            choice_state["searched"] = True
            choice_state["released"] = False
            choice_state["entry_tabs"] = 0
            choice_state["entry_grabbed"] = _grab_focus(entry)
            return
        if entry is not None and not choice_state["released"]:
            if choice_state["entry_grabbed"] or _holds_focus(entry, atspi):
                choice_state["released"] = True
                print("[gui-install] Requesting host sendkey: shift", flush=True)
                return
            if choice_state["entry_tabs"] < MAX_ENTRY_TABS:
                choice_state["entry_tabs"] += 1
                send_walk_key("tab")
                return
            # Focus never reached the entry; look through the unfiltered rows.
            choice_state["released"] = True
        radio = find_radio(win, atspi, win_w, titles)
        if radio is None:
            choice_state["searches"] += 1
            if stage == "timezone" and choice_state["searches"] >= MAX_TIMEZONE_SEARCHES:
                # The installer allows Next with no zone; the image keeps its own.
                btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
                if btn_next is not None:
                    print(
                        f"[gui-install] Warning: no {titles[0]!r} row appeared; "
                        "keeping the image's timezone",
                        flush=True,
                    )
                    activate(btn_next)
                    return
            # Rows may still be loading; type the query again next time so
            # the filter runs over them.
            if entry is not None:
                set_entry_text(entry, "")
                choice_state["searched"] = False
            return

        if is_checked(radio, atspi):
            btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
            if btn_next is not None:
                activate(btn_next)
            return

        if _has_action(radio) and not choice_state["activated"]:
            choice_state["activated"] = True
            activate(radio)
            return

        focused = find_focused_node(win, atspi, win_w, win_h=win_h)
        if (
            focused is not None
            and focused.get_role()
            in (atspi.Role.LIST_ITEM, atspi.Role.RADIO_BUTTON, atspi.Role.CHECK_BOX)
            and (focused.get_name() or "").strip().lower() in titles
        ):
            print("[gui-install] Requesting host sendkey: ret", flush=True)
            return

        if not choice_state["grabbed"]:
            choice_state["grabbed"] = True
            if _grab_focus(radio):
                return

        if _is_walkable_list_row(focused, atspi) and choice_state["downs"] < MAX_LIST_DOWNS:
            choice_state["downs"] += 1
            send_walk_key("down")
        else:
            choice_state["downs"] = 0
            send_walk_key("tab")

    def handle_row_then_next(
        win,
        win_w: int,
        win_h: int,
        stage: str,
        wanted: Callable[[list[str]], bool],
    ) -> None:
        """Check the wanted radio row, then press Next with it checked.

        As on the keyboard page, the rows and their CheckButtons have no
        AT-SPI actions, so an unchecked one takes a real key from the host.
        One step per welcome_settle: a second Next on the disk page would
        stack a second confirmation dialog.
        """
        state = row_pages.setdefault(
            stage, {"last_try": None, "wait": None, "activated": False, "grabbed": False, "walks": 0}
        )
        now = time.monotonic()
        wait = welcome_settle if state["wait"] is None else state["wait"]
        if state["last_try"] is not None and now - state["last_try"] < wait:
            return
        found = find_check_row(win, atspi, win_w, wanted)
        if found is None:
            return
        row, check = found
        state["last_try"] = now
        state["wait"] = None

        if is_checked(check, atspi):
            btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
            if btn_next is not None:
                activate(btn_next)
            return
        if _has_action(check) and not state["activated"]:
            state["activated"] = True
            activate(check)
            return
        if _holds_focus(row, atspi):
            print("[gui-install] Requesting host sendkey: ret", flush=True)
            return
        if not state["grabbed"]:
            state["grabbed"] = True
            if _grab_focus(check):
                return

        key = "tab"
        focused = find_focused_node(win, atspi, win_w, win_h=win_h)
        if _is_walkable_list_row(focused, atspi) and state["walks"] < MAX_LIST_DOWNS:
            state["walks"] += 1
            # Arrow keys stop at the ends of a list: head towards the row.
            rows = list(iter_showing(win, atspi, win_w, require_showing=False))
            key = "up" if focused in rows and rows.index(focused) > rows.index(row) else "down"
        else:
            state["walks"] = 0
        state["wait"] = min(welcome_settle, WALK_KEY_INTERVAL)
        print(f"[gui-install] Requesting host sendkey: {key}", flush=True)

    def find_welcome_row(win, win_w: int, win_h: int):
        for node in iter_showing(win, atspi, win_w, win_h=win_h):
            if node.get_role() in (atspi.Role.LIST_ITEM, atspi.Role.PUSH_BUTTON):
                txt = subtree_text(node).strip().lower()
                if txt.startswith("install") and "install location" not in txt and "confirm installation" not in txt:
                    return node
        return None

    def step_unclicked_return(win, win_w: int, win_h: int) -> None:
        """Report whether Return works on the welcome page left untouched.

        Nothing is clicked or focused first, so a window the compositor gave no
        keyboard focus shows up as a page that does not advance. Report only:
        the welcome methods take over either way.
        """
        now = time.monotonic()
        if unclicked["sent"] is None:
            if now - unclicked["seen"] < welcome_settle:
                return
            report = focus_report(win, atspi, win_w, win_h)
            append_log(atspi_log, "welcome focus before unclicked Return", report)
            unclicked["focus"] = "; ".join(report.splitlines())
            unclicked["sent"] = now
            print("[gui-install] Requesting host sendkey: ret", flush=True)
        elif now - unclicked["sent"] >= welcome_settle:
            unclicked["done"] = True
            result = "advanced" if find_welcome_row(win, win_w, win_h) is None else "did not advance"
            line = f"welcome unclicked Return: {result} ({unclicked['focus']})"
            print(f"[gui-install] {line}", flush=True)
            append_log(atspi_log, "unclicked Return result", line)

    while time.monotonic() < deadline:
        win = get_window()
        cur_win = win
        if last_stage != "installing" and time.monotonic() - last_change > stall_timeout:
            dump = write_dump(atspi_log, f"stall in stage {last_stage or 'none'}", win)
            raise RuntimeError(
                f"GUI installer stalled: no stage change for {stall_timeout:.0f}s "
                f"(last stage: {last_stage or 'none'}). Accessible tree:\n{dump}"
            )
        if win is None:
            time.sleep(poll_interval)
            continue
        win_w, win_h = _window_bounds(win, atspi)
        texts = collect_texts(win, atspi, win_w, win_h=win_h)
        joined = "\n".join(texts)
        lower = joined.lower()

        if "installation failed" in lower or find_button(win, atspi, win_w, "Try Again", win_h=win_h) is not None:
            raise RuntimeError(f"GUI installer reported installation failed:\n{joined}")

        # bootc-installer 3.0.0 renames the template's "Finished!" / "Reboot
        # Now" to "Ohio is installed" / "Restart now" when it shows the page.
        if (
            "finished!" in lower
            or find_button(win, atspi, win_w, "Reboot Now", win_h=win_h) is not None
            or (
                "is installed" in lower
                and find_button(win, atspi, win_w, "Restart now", win_h=win_h) is not None
            )
        ):
            log_stage("done")
            return {"finished": True, "summary": joined}

        # Until its result is in, the unclicked Return is all that happens.
        if unclicked["seen"] is not None and not unclicked["done"]:
            step_unclicked_return(win, win_w, win_h)
            if not unclicked["done"]:
                time.sleep(poll_interval)
                continue

        # Confirm page
        if any(marker in lower for marker in CONFIRM_MARKERS):
            log_stage("confirm")
            if not confirmed:
                # Summary rows below the fold count too.
                summary = "\n".join(collect_texts(win, atspi, win_w, require_showing=False))
                verify_confirm_summary(summary, expected_image)
                btn_install = find_button(win, atspi, win_w, "Install", require_sensitive=True, win_h=win_h)
                if btn_install is not None:
                    print("[gui-install] Confirm summary verified (Btrfs + Ohio); clicking Install...", flush=True)
                    if activate(btn_install):
                        confirmed = True
            time.sleep(poll_interval)
            continue

        # Progress page (Cancel button, "Do not power off the computer.", or
        # "Show Console Output" in bootc-installer 3.0+)
        if (
            find_button(win, atspi, win_w, "Cancel", win_h=win_h) is not None
            or "do not power off the computer" in lower
            or find_button(win, atspi, win_w, "Show Console Output", win_h=win_h) is not None
        ) and "confirm changes" not in lower:
            log_stage("installing")
            time.sleep(poll_interval)
            continue

        # Disk confirm dialog, opened by Next on the disk page
        if "confirm changes" in lower:
            log_stage("disk-confirm-modal")
            btn_apply = find_button(win, atspi, win_w, "Confirm Changes", require_sensitive=True, win_h=win_h)
            now = time.monotonic()
            # Once: the dialog stays in the tree while it closes, and each
            # click moves the wizard one page on.
            if btn_apply is not None and (
                modal_last_try is None or now - modal_last_try >= welcome_settle
            ):
                modal_last_try = now
                activate(btn_apply)
            time.sleep(poll_interval)
            continue

        # Disk page: always shown. /dev/vda is the only disk ever erased.
        if "install location" in lower:
            log_stage("disk")
            if any(marker in lower for marker in NO_DISK_MARKERS):
                raise RuntimeError(f"GUI installer detected no eligible disk:\n{joined}")
            handle_row_then_next(
                win, win_w, win_h, "disk", lambda texts: any("/dev/vda" in t for t in texts)
            )
            time.sleep(poll_interval)
            continue

        # Create User page
        if "create user" in lower:
            log_stage("user")
            if not user_filled:
                name_e = find_entry_by_title(win, atspi, win_w, "Name", win_h=win_h)
                user_e = find_entry_by_title(win, atspi, win_w, "Username", win_h=win_h)
                pw_e = find_entry_by_title(win, atspi, win_w, "Password", win_h=win_h)
                pw2_e = find_entry_by_title(win, atspi, win_w, "Confirm Password", win_h=win_h)
                if all(e is not None for e in (name_e, user_e, pw_e, pw2_e)):
                    set_entry_text(name_e, fullname)
                    set_entry_text(user_e, username)
                    set_entry_text(pw_e, password)
                    set_entry_text(pw2_e, password)
                    user_filled = True
                    print(f"[gui-install] Filled user account '{username}'", flush=True)
            btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
            if btn_next is not None:
                activate(btn_next)
            time.sleep(poll_interval)
            continue

        # Disk Encryption page: one radio row per choice, Passphrase
        # preselected, so a plain install has to pick the unencrypted row.
        if "disk encryption" in lower:
            log_stage("encryption")
            handle_row_then_next(
                win, win_w, win_h, "encryption", lambda texts: "no encryption" in texts
            )
            time.sleep(poll_interval)
            continue

        # QR Companion page
        btn_skip = find_button(win, atspi, win_w, "Skip", require_sensitive=True, win_h=win_h)
        if btn_skip is not None:
            log_stage("qr-companion")
            activate(btn_skip)
            time.sleep(poll_interval)
            continue

        # Language / Keyboard / Timezone pages
        matched_choice_stage = False
        for stage, markers, search_query, preferred_tokens in CHOICE_PAGES:
            if any(marker in lower for marker in markers):
                handle_choice_page(win, win_w, win_h, stage, search_query, preferred_tokens)
                matched_choice_stage = True
                break
        if matched_choice_stage:
            time.sleep(poll_interval)
            continue

        # Welcome page: first the untouched Return above. Then the action
        # interface; when the page does not change within welcome_settle
        # seconds, focus the row and send Return, then look for a Next or
        # Install button by name, then request a host-side QEMU sendkey ret
        # (for Wayland where AT-SPI actions and keyboard synthesis cannot
        # trigger GtkListBoxRow), and start over.
        # Only before any later stage: its "Install" match would otherwise
        # click Install on a page that was not recognised, and so not verified.
        node = (
            find_welcome_row(win, win_w, win_h)
            if last_stage in ("", "welcome")
            else None
        )
        if node is not None:
            log_stage("welcome")
            now = time.monotonic()
            if unclicked["seen"] is None:
                unclicked["seen"] = now
                time.sleep(poll_interval)
                continue
            if welcome_last_try is None or now - welcome_last_try >= welcome_settle:
                method = ("action", "keyboard", "button", "host-sendkey")[welcome_tries % 4]
                # Two rounds of the four methods, plus the state after
                # the last one. Each report shows what the method before
                # it left behind.
                if welcome_tries < 9:
                    append_log(
                        atspi_log,
                        f"welcome before {method}",
                        focus_report(win, atspi, win_w, win_h),
                    )
                # A whole round changed nothing: have the host picture
                # the screen now, before it can blank.
                if welcome_tries == 4:
                    print("[gui-install] Requesting host screendump", flush=True)
                welcome_tries += 1
                welcome_last_try = now
                print(f"[gui-install] Welcome: trying {method}", flush=True)
                if method == "action":
                    activate(node)
                elif method == "keyboard":
                    focus_and_press_return(node, atspi)
                elif method == "button":
                    for label in ("Next", "Install"):
                        btn = find_button(win, atspi, win_w, label, require_sensitive=True, win_h=win_h)
                        if btn is not None:
                            activate(btn)
                            break
                else:
                    print("[gui-install] Requesting host sendkey: ret", flush=True)

        # Generic header Next fallback
        btn_next = find_button(win, atspi, win_w, "Next", require_sensitive=True, win_h=win_h)
        if btn_next is not None:
            activate(btn_next)

        time.sleep(poll_interval)

    dump = write_dump(atspi_log, f"timeout in stage {last_stage or 'none'}", get_window())
    raise TimeoutError(
        f"GUI installation did not finish within {timeout:.0f}s (last stage: {last_stage or 'none'}). "
        f"Accessible tree:\n{dump}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fullname", default="Ohio Test")
    parser.add_argument("--username", default="ohiotest")
    parser.add_argument("--password", default="ohiotest")
    parser.add_argument("--expected-image", default="ghcr.io/tuna-os/ohio:testing")
    parser.add_argument("--timeout", type=float, default=1800.0)
    parser.add_argument("--stall-timeout", type=float, default=300.0)
    parser.add_argument("--atspi-log", default="/tmp/gui-installer-atspi.log")
    args = parser.parse_args()

    ensure_session_env()
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    Atspi.init()
    connect_installer_window(Atspi, timeout=60.0)
    outcome = drive_wizard(
        get_window=lambda: find_installer_window(Atspi),
        atspi=Atspi,
        fullname=args.fullname,
        username=args.username,
        password=args.password,
        expected_image=args.expected_image,
        timeout=args.timeout,
        stall_timeout=args.stall_timeout,
        atspi_log=args.atspi_log,
    )
    print(f"[gui-install] Completed: finished={outcome['finished']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
