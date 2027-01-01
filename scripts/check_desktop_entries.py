#!/usr/bin/env python3
"""Check that unguarded desktop entries in a rootfs resolve to executables.

The image's own launchers must not open a terminal either, unless NoDisplay
keeps them out of the app grid.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path, PurePosixPath
import stat
import sys

STANDARD_PATH = (
    "/usr/local/bin",
    "/usr/bin",
    "/usr/local/sbin",
    "/usr/sbin",
    "/bin",
    "/sbin",
)

SCAN_DIRS = (
    "usr/share/applications",
    "usr/local/share/applications",
    "etc/xdg/autostart",
    "usr/etc/xdg/autostart",
    "usr/share/wayland-sessions",
    "usr/share/xsessions",
    "usr/share/xdg-terminals",
)

# Common ships these two launchers in /usr/share/applications while their
# binaries are installed at first boot into /var/home/linuxbrew/.linuxbrew
# by brew-preinstall.service. Accept them in a sealed root only when the
# matching preinstall Brewfile is present.
HOMEBREW_PREINSTALL_WRAPPERS = {
    "/home/linuxbrew/.linuxbrew/bin/bluefin-report-wrapper": (
        "usr/share/ublue-os/homebrew/preinstall.d/bluefin-report.Brewfile"
    ),
    "/home/linuxbrew/.linuxbrew/bin/chairlift-wrapper": (
        "usr/share/ublue-os/homebrew/preinstall.d/chairlift.Brewfile"
    ),
}

_STRING_ESCAPES = {
    "s": " ",
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "\\": "\\",
}

_EXEC_QUOTE_ESCAPES = set('"\\$`')


def _unescape_desktop_string(value: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            if nxt in _STRING_ESCAPES:
                out.append(_STRING_ESCAPES[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_exec(raw: str) -> list[str]:
    """Split an XDG Desktop Entry Exec string into argv tokens."""
    value = _unescape_desktop_string(raw)
    args: list[str] = []
    current: list[str] = []
    in_token = False
    in_quotes = False
    i = 0
    while i < len(value):
        ch = value[i]
        if in_quotes:
            if ch == "\\" and i + 1 < len(value) and value[i + 1] in _EXEC_QUOTE_ESCAPES:
                current.append(value[i + 1])
                i += 2
                continue
            if ch == '"':
                in_quotes = False
                i += 1
                continue
            current.append(ch)
            in_token = True
            i += 1
            continue

        if ch in (" ", "\t", "\n", "\r"):
            if in_token:
                args.append("".join(current))
                current = []
                in_token = False
            i += 1
            continue
        if ch == '"':
            in_quotes = True
            in_token = True
            i += 1
            continue
        current.append(ch)
        in_token = True
        i += 1

    if in_quotes:
        raise ValueError(f"unterminated quote in Exec={raw!r}")
    if in_token:
        args.append("".join(current))
    return args


def parse_desktop_file(path: Path) -> dict[str, dict[str, str]]:
    """Parse groups and key=value entries from a desktop file."""
    groups: dict[str, dict[str, str]] = {}
    current_group: str | None = None
    for raw_line in path.read_text(encoding="utf-8", errors="surrogateescape").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current_group = line[1:-1].strip()
            groups.setdefault(current_group, {})
            continue
        if current_group is None or "=" not in line:
            continue
        key, val = line.split("=", 1)
        groups[current_group][key.strip()] = val.lstrip()
    return groups


def _resolve_in_root(root: Path, posix_path: str, max_symlinks: int = 40) -> Path | None:
    """Resolve an absolute POSIX path inside `root` without escaping to host."""
    if not posix_path.startswith("/"):
        return None
    parts = [p for p in PurePosixPath(posix_path).parts if p not in ("/", ".", "")]
    resolved: list[str] = []
    symlinks_seen = 0
    queue = list(parts)
    while queue:
        part = queue.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if resolved:
                resolved.pop()
            continue
        resolved.append(part)
        candidate = root.joinpath(*resolved)
        try:
            st = os.lstat(candidate)
        except OSError:
            return None
        if stat.S_ISLNK(st.st_mode):
            symlinks_seen += 1
            if symlinks_seen > max_symlinks:
                return None
            target = os.readlink(candidate)
            target_parts = [p for p in target.split("/") if p not in ("", ".")]
            if target.startswith("/"):
                resolved = []
            else:
                resolved.pop()
            queue = target_parts + queue
    return root.joinpath(*resolved)


def _resolve_dir_in_root(root: Path, posix_path: str) -> Path | None:
    target = _resolve_in_root(root, posix_path)
    if target is None:
        return None
    try:
        st = os.lstat(target)
    except OSError:
        return None
    return target if stat.S_ISDIR(st.st_mode) else None


def resolve_command(root: Path, command: str) -> bool:
    """Return True if `command` resolves to an executable file under `root`."""
    if not command:
        return False
    if "/" in command:
        if not command.startswith("/"):
            return False
        candidates = [command]
    else:
        candidates = [f"{directory}/{command}" for directory in STANDARD_PATH]

    for posix_path in candidates:
        resolved = _resolve_in_root(root, posix_path)
        if resolved is None:
            continue
        try:
            st = os.lstat(resolved)
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode) and (st.st_mode & 0o111) != 0:
            return True
    return False


def _unwrap_env_command(args: list[str]) -> str | None:
    """Return the wrapped command if `args` invokes `env` with simple options."""
    i = 1
    while i < len(args):
        arg = args[i]
        if arg == "--":
            i += 1
            break
        if arg in ("-i", "--ignore-environment", "-0", "--null", "-v", "--debug"):
            i += 1
            continue
        if arg in ("-u", "--unset", "-C", "--chdir", "-S", "--split-string"):
            if arg in ("-S", "--split-string"):
                return None
            i += 2
            continue
        if arg.startswith(("--unset=", "--chdir=")):
            i += 1
            continue
        if arg.startswith("-"):
            return None
        if "=" in arg:
            i += 1
            continue
        return arg
    return args[i] if i < len(args) else None


def _is_exec_resolvable(root: Path, raw_exec: str) -> tuple[bool, str]:
    try:
        args = split_exec(raw_exec)
    except ValueError as err:
        return False, str(err)
    if not args or not args[0]:
        return False, "empty Exec command"

    command = args[0]
    brewfile = HOMEBREW_PREINSTALL_WRAPPERS.get(command)
    if brewfile is not None and not resolve_command(root, command):
        resolved_brewfile = _resolve_in_root(root, "/" + brewfile)
        if resolved_brewfile is not None:
            try:
                if stat.S_ISREG(os.lstat(resolved_brewfile).st_mode):
                    return True, ""
            except OSError:
                pass
        return False, f"command {command!r} missing and preinstall Brewfile /{brewfile} absent"

    if not resolve_command(root, command):
        return False, f"command {command!r} not found in image"

    if command in ("env", "/usr/bin/env", "/bin/env"):
        wrapped = _unwrap_env_command(args)
        if wrapped is not None and not resolve_command(root, wrapped):
            return False, f"wrapped command {wrapped!r} not found in image"

    return True, ""


def check_desktop_file(
    root: Path, desktop_file: Path, content_path: Path | None = None
) -> list[str]:
    """Validate one desktop file; return a list of failure descriptions."""
    rel = desktop_file.relative_to(root).as_posix()
    target = content_path or desktop_file
    try:
        groups = parse_desktop_file(target)
    except OSError as err:
        return [f"{rel}: cannot read desktop entry: {err}"]

    entry = groups.get("Desktop Entry")
    if entry is None:
        return []

    if entry.get("Hidden", "").lower() == "true":
        return []

    entry_type = entry.get("Type", "Application")
    if entry_type != "Application":
        return []

    try_exec = entry.get("TryExec", "").strip()
    if try_exec:
        try_cmd = _unescape_desktop_string(try_exec)
        if not resolve_command(root, try_cmd):
            # Entry is explicitly guarded by an absent TryExec target.
            return []

    errors: list[str] = []
    dbus_activatable = entry.get("DBusActivatable", "").lower() == "true"
    no_display = entry.get("NoDisplay", "").lower() == "true"
    terminal = entry.get("Terminal", "").strip().lower() == "true"
    in_grid = "/share/applications/" in f"/{rel}"
    if terminal and not no_display and in_grid:
        errors.append(f"{rel}: [Desktop Entry] shown in the app grid but opens a terminal")
    exec_val = entry.get("Exec", "").strip()
    if not exec_val:
        # A NoDisplay entry with no Exec launches nothing: it only names an
        # app id and icon for windows, like QEMU's own qemu.desktop.
        if not dbus_activatable and not no_display:
            errors.append(f"{rel}: [Desktop Entry] missing Exec= and DBusActivatable is not true")
    else:
        ok, reason = _is_exec_resolvable(root, exec_val)
        if not ok:
            errors.append(f"{rel}: [Desktop Entry] unguarded Exec={exec_val!r}: {reason}")

    for group_name, fields in groups.items():
        if not group_name.startswith("Desktop Action "):
            continue
        action_exec = fields.get("Exec", "").strip()
        if not action_exec:
            continue
        ok, reason = _is_exec_resolvable(root, action_exec)
        if not ok:
            errors.append(f"{rel}: [{group_name}] unguarded Exec={action_exec!r}: {reason}")

    return errors


def check_root(root: Path) -> tuple[int, list[str]]:
    """Scan all desktop entries under `root`. Return (checked_count, errors)."""
    checked = 0
    errors: list[str] = []
    seen: set[Path] = set()
    for scan_rel in SCAN_DIRS:
        scan_dir = _resolve_dir_in_root(root, "/" + scan_rel)
        if scan_dir is None or scan_dir in seen:
            continue
        seen.add(scan_dir)
        for desktop_file in sorted(scan_dir.rglob("*.desktop")):
            rel = desktop_file.relative_to(root).as_posix()
            resolved_entry = _resolve_in_root(root, "/" + rel)
            if resolved_entry is None:
                continue
            try:
                if not stat.S_ISREG(os.lstat(resolved_entry).st_mode):
                    continue
            except OSError:
                continue
            checked += 1
            errors.extend(check_desktop_file(root, desktop_file, resolved_entry))
    return checked, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("/"),
        help="Sysroot directory to inspect (default: /)",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"FATAL: root directory does not exist: {root}", file=sys.stderr)
        return 1

    checked, errors = check_root(root)
    if errors:
        print(
            f"FAIL: {len(errors)} desktop entry issue(s) across {checked} entries:",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"PASS: checked {checked} desktop entries under {root}, all unguarded commands resolve and none opens a terminal")
    return 0


if __name__ == "__main__":
    sys.exit(main())
