"""Shared Flatpak preinstall.d parsing, listing, and atomic state helpers.

Installed to /usr/lib/ohio/python/ohio_flatpak_preinstall.py by
bluefin/firstboot-services.bst and used by both `ohio-flatpak-preinstall` and
`ohio-flatpak-preinstall-notify`.
"""
from __future__ import annotations

import configparser
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

DEFAULT_USR_PREINSTALL_DIR = Path("/usr/share/flatpak/preinstall.d")
DEFAULT_ETC_PREINSTALL_DIR = Path("/etc/flatpak/preinstall.d")
DEFAULT_STATE_FILE = Path("/var/lib/ohio/flatpak-preinstall-state.json")
DEFAULT_REPO_CONFIG = Path("/var/lib/flatpak/repo/config")

SECTION_PREFIX = "Flatpak Preinstall "


@dataclass(frozen=True)
class PreinstallRef:
    is_runtime: bool
    ref_id: str
    branch: str

    @property
    def key(self) -> str:
        kind = "runtime" if self.is_runtime else "app"
        return f"{kind}/{self.ref_id}/{self.branch}"


@dataclass
class _PreinstallEntry:
    is_runtime: bool = False
    branch: str = "master"
    install: bool = True


def parse_bool(raw: str, default: bool) -> bool:
    val = raw.strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return default


def _collect_preinstall_paths(usr_dir: Path, etc_dir: Path) -> list[Path]:
    """Return ordered .preinstall paths: /usr first, then /etc."""
    paths: list[Path] = []
    for directory in (usr_dir, etc_dir):
        if directory.is_dir():
            for entry in sorted(directory.iterdir()):
                if entry.name.endswith(".preinstall"):
                    paths.append(entry)
    return paths


def load_declared_refs(
    usr_dir: Path,
    etc_dir: Path,
    log_prefix: str = "ohio-flatpak-preinstall",
) -> list[PreinstallRef]:
    """Collect active declared preinstall refs, merging /usr then /etc by ID."""
    entries: dict[str, _PreinstallEntry] = {}
    for path in _collect_preinstall_paths(usr_dir, etc_dir):
        try:
            if path.is_symlink() and os.readlink(path) == "/dev/null":
                continue
            if not path.is_file() or path.stat().st_size == 0:
                continue
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{log_prefix}: warning: could not read {path}: {exc}", file=sys.stderr)
            continue

        parser = configparser.RawConfigParser(interpolation=None, strict=False)
        parser.optionxform = str  # type: ignore[assignment]
        try:
            parser.read_string(text)
        except configparser.Error as exc:
            print(f"{log_prefix}: warning: could not parse {path}: {exc}", file=sys.stderr)
            continue

        for section in parser.sections():
            if not section.startswith(SECTION_PREFIX):
                continue
            ref_id = section[len(SECTION_PREFIX):].strip()
            if not ref_id:
                continue
            entry = entries.setdefault(ref_id, _PreinstallEntry())
            if parser.has_option(section, "IsRuntime"):
                entry.is_runtime = parse_bool(parser.get(section, "IsRuntime"), entry.is_runtime)
            if parser.has_option(section, "Branch"):
                entry.branch = parser.get(section, "Branch").strip() or "master"
            if parser.has_option(section, "Install"):
                entry.install = parse_bool(parser.get(section, "Install"), entry.install)

    return [
        PreinstallRef(is_runtime=entry.is_runtime, ref_id=ref_id, branch=entry.branch)
        for ref_id, entry in entries.items()
        if entry.install
    ]


def parse_app_branch_lines(stdout: str, is_runtime: bool) -> set[tuple[bool, str, str]]:
    """Parse `flatpak list/remote-ls --columns=application:f,branch:f` lines.

    When stdout is not a TTY (or FLATPAK_FANCY_OUTPUT=0), Flatpak omits the
    header and prints `<id>\\t<branch>` per row without ellipsizing (`:f`,
    flatpak-list(1), flatpak-remote-ls(1), app/flatpak-table-printer.c). Any
    non-empty line that does not parse as `<id> <branch>` raises ValueError so
    format mismatches are never treated as an empty listing.
    """
    refs: set[tuple[bool, str, str]] = set()
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2 or "/" in parts[0] or "/" in parts[1]:
            raise ValueError(f"unexpected flatpak listing line: {line!r}")
        refs.add((is_runtime, parts[0], parts[1]))
    return refs


def load_preinstalled_refs(repo_config: Path) -> set[tuple[bool, str, str]]:
    """Return refs Flatpak recorded as preinstalled (`xa.preinstalled`).

    The value is a `;`-separated list of full refs (`app/<id>/<arch>/<branch>`
    or `runtime/...`) in the `[core]` group of the repo config. A missing file
    or key means nothing was preinstalled yet. A malformed ref raises
    ValueError so a format change cannot silently pass as "nothing recorded".
    """
    if not repo_config.is_file():
        return set()
    parser = configparser.RawConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment]
    try:
        parser.read_string(repo_config.read_text(encoding="utf-8"))
    except (OSError, configparser.Error) as exc:
        raise ValueError(f"could not read {repo_config}: {exc}") from exc
    raw = parser.get("core", "xa.preinstalled", fallback="")
    refs: set[tuple[bool, str, str]] = set()
    for item in raw.split(";"):
        item = item.strip()
        if not item:
            continue
        parts = item.split("/")
        if len(parts) != 4 or parts[0] not in ("app", "runtime") or not all(parts[1:]):
            raise ValueError(f"unexpected xa.preinstalled entry: {item!r}")
        refs.add((parts[0] == "runtime", parts[1], parts[3]))
    return refs


def parse_remote_names(stdout: str) -> list[str]:
    """Parse `flatpak remotes --system --columns=name` output."""
    remotes: list[str] = []
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line:
            continue
        if any(ch.isspace() for ch in line) or "/" in line:
            raise ValueError(f"unexpected flatpak remotes line: {line!r}")
        remotes.append(line)
    return remotes


def matches_ref_set(entry: PreinstallRef, ref_set: set[tuple[bool, str, str]]) -> bool:
    return (entry.is_runtime, entry.ref_id, entry.branch) in ref_set


def write_json_atomic(
    path: Path,
    data: dict[str, object],
    tmp_prefix: str,
    log_prefix: str = "ohio-flatpak-preinstall",
) -> None:
    """Write JSON atomically with 0o600 permissions."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2) + "\n"
        fd, tmp_path = tempfile.mkstemp(prefix=tmp_prefix, dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    except OSError as exc:
        print(f"{log_prefix}: warning: could not write {path}: {exc}", file=sys.stderr)


def run_flatpak(
    flatpak_bin: str,
    args: list[str],
    env: dict[str, str],
    capture: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [flatpak_bin, *args],
        env=env,
        capture_output=capture,
        text=True,
        check=False,
    )


class FlatpakCommandError(RuntimeError):
    def __init__(self, message: str, returncode: int = 1) -> None:
        super().__init__(message)
        self.returncode = returncode


def query_refs(
    flatpak_bin: str,
    env: dict[str, str],
    subcommand: str,
    need_apps: bool,
    need_runtimes: bool,
    extra_args: list[str] | None = None,
) -> set[tuple[bool, str, str]]:
    """Query installed or remote refs via `--columns=application:f,branch:f`."""
    refs: set[tuple[bool, str, str]] = set()
    tail = extra_args or []
    for is_runtime, flag in ((False, "--app"), (True, "--runtime")):
        if (is_runtime and not need_runtimes) or (not is_runtime and not need_apps):
            continue
        proc = run_flatpak(
            flatpak_bin,
            [subcommand, "--system", flag, "--columns=application:f,branch:f", *tail],
            env,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise FlatpakCommandError(detail or f"exit {proc.returncode}", proc.returncode)
        refs.update(parse_app_branch_lines(proc.stdout, is_runtime=is_runtime))
    return refs
