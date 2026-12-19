"""Shared backup / rollback framework for Ohio boot-time /etc migrations.

One owner for the rules every migration obeys: checksummed backups with a
manifest, atomic writes, paths confined to the root, a status file, and the
rollback hold (after an explicit ``rollback`` a later ``boot`` leaves the
restored files alone until ``apply`` runs).

Used by ohio-pam-migrate, ohio-pam-keyring-migrate and ohio-nvidia-migrate.
Installed to /usr/lib/ohio/python/ by tuna/migrate-common.bst.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

ROLLBACK_HOLD_FILENAME = "rollback-hold.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def resolve_within_root(root: Path, candidate: Path) -> Path | None:
    """Resolve candidate strictly while refusing symlink escapes outside root."""
    root_real = root.resolve()
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return None
    if resolved == root_real or root_real in resolved.parents:
        return resolved
    return None


def is_symlink_confined(root: Path, link_path: Path) -> bool:
    """Return True if link_path's parent stays within root without following link_path itself."""
    root_real = root.resolve()
    parent_real = resolve_within_root(root, link_path.parent)
    if parent_real is None:
        return False
    return root_real == parent_real or root_real in parent_real.parents


def is_ignored_filename(name: str, ignored_suffixes: tuple[str, ...]) -> bool:
    return name.startswith(".") or any(name.endswith(suffix) for suffix in ignored_suffixes)


def atomic_write_bytes(target: Path, data: bytes, mode: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
        dir_fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def write_status(status_path: Path, payload: dict[str, Any], tool: str) -> None:
    try:
        atomic_write_bytes(status_path, _json_bytes(payload), 0o600)
    except OSError as exc:
        print(f"{tool}: note: could not write status file {status_path}: {exc}", file=sys.stderr)


# --- rollback hold -----------------------------------------------------------


def hold_file_path(backup_base: Path) -> Path:
    return backup_base / ROLLBACK_HOLD_FILENAME


def clear_rollback_hold(backup_base: Path) -> None:
    hold_file_path(backup_base).unlink(missing_ok=True)


def load_rollback_hold(backup_base: Path) -> dict[str, Any] | None:
    """Return the parsed hold file, or None if absent or unreadable."""
    hold_path = hold_file_path(backup_base)
    if not hold_path.is_file():
        return None
    try:
        hold = json.loads(hold_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return hold if isinstance(hold, dict) else None


def write_rollback_hold(backup_base: Path, backup_id: Any, **held: dict[str, str]) -> None:
    """Record what an explicit rollback restored (``files=``, ``symlinks=`` ...)."""
    backup_base.mkdir(parents=True, exist_ok=True)
    os.chmod(backup_base, 0o700)
    payload: dict[str, Any] = {
        "schema": 1,
        "backup_id": backup_id,
        "rolled_back_at": datetime.now(timezone.utc).isoformat(),
        **held,
    }
    atomic_write_bytes(hold_file_path(backup_base), _json_bytes(payload), 0o600)


def is_held_after_rollback(root: Path, plans: list[Any], backup_base: Path) -> bool:
    """Return True if all planned files match an active explicit rollback hold."""
    if not plans:
        return False
    hold = load_rollback_hold(backup_base)
    if hold is None:
        return False
    expected = hold.get("files", {})
    if not isinstance(expected, dict) or not expected:
        return False
    for plan in plans:
        if expected.get(plan.path) != plan.original_sha256:
            return False
        target = root / plan.path.lstrip("/")
        if not target.is_file() or sha256_bytes(target.read_bytes()) != plan.original_sha256:
            return False
    return True


# --- backups -----------------------------------------------------------------


def new_backup_dir(backup_base: Path) -> tuple[str, Path]:
    """Create a fresh private backup directory under backup_base."""
    backup_base.mkdir(parents=True, exist_ok=True)
    os.chmod(backup_base, 0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_id = f"{stamp}-{os.getpid()}"
    backup_dir = backup_base / backup_id
    suffix = 0
    while backup_dir.exists():
        suffix += 1
        backup_id = f"{stamp}-{os.getpid()}-{suffix}"
        backup_dir = backup_base / backup_id
    backup_dir.mkdir(parents=True, mode=0o700)
    return backup_id, backup_dir


def write_manifest(
    backup_base: Path,
    backup_dir: Path,
    backup_id: str,
    files: list[dict[str, Any]],
    **extra: Any,
) -> None:
    """Persist the manifest, then point ``latest`` at the backup atomically."""
    manifest = {
        "schema": 1,
        "backup_id": backup_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": files,
        **extra,
    }
    atomic_write_bytes(backup_dir / "manifest.json", _json_bytes(manifest), 0o600)
    latest_link = backup_base / "latest"
    tmp_link = backup_base / f".latest.{os.getpid()}"
    tmp_link.unlink(missing_ok=True)
    os.symlink(backup_id, tmp_link)
    os.replace(tmp_link, latest_link)


def load_backup_manifest(backup_base: Path, backup_id: str | None, label: str) -> tuple[Path, dict[str, Any]]:
    """Locate a backup (default: latest) and return (backup_dir, manifest)."""
    if backup_id:
        target_dir = resolve_within_root(backup_base, backup_base / backup_id)
    else:
        latest = backup_base / "latest"
        target_dir = resolve_within_root(backup_base, latest) if latest.is_symlink() else None

    if target_dir is None or not target_dir.is_dir():
        raise FileNotFoundError(f"no {label} migration backup found under {backup_base}")

    manifest_path = target_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"backup manifest missing: {manifest_path}")
    return target_dir, json.loads(manifest_path.read_text(encoding="utf-8"))


def restore_manifest_files(
    root: Path,
    target_dir: Path,
    manifest: dict[str, Any],
    *,
    confine: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """Verify checksums and atomically restore files; return (restored, hold_files)."""
    restored: list[str] = []
    hold_files: dict[str, str] = {}
    for item in manifest.get("files", []):
        backup_file = resolve_within_root(target_dir, target_dir / item["backup_rel"])
        if backup_file is None or not backup_file.is_file():
            raise FileNotFoundError(f"backup payload missing for {item.get('path')}")
        payload = backup_file.read_bytes()
        digest = sha256_bytes(payload)
        expected_sha = item.get("original_sha256")
        if expected_sha and digest != expected_sha:
            raise RuntimeError(f"backup checksum mismatch for {backup_file}")
        dest = root / item["path"].lstrip("/")
        if confine and not is_symlink_confined(root, dest):
            raise RuntimeError(f"refusing to restore path outside root: {dest}")
        if dest.is_symlink():
            raise RuntimeError(f"refusing to overwrite symlink {dest}")
        atomic_write_bytes(dest, payload, int(item.get("mode", 0o644)))
        restored.append(item["path"])
        hold_files[item["path"]] = digest
    return restored, hold_files


# --- text-file plans (the PAM migrations) -----------------------------------


def apply_text_plans(root: Path, plans: list[Any], backup_base: Path) -> dict[str, Any]:
    """Back up original service files, then atomically write the migrated text."""
    if not plans:
        return {"applied": [], "backup_id": None, "backup_dir": None}

    backup_id, backup_dir = new_backup_dir(backup_base)

    manifest_files: list[dict[str, Any]] = []
    # Phase 1: persist and fsync all backups before touching the targets.
    for plan in plans:
        atomic_write_bytes(backup_dir / plan.service, plan.original_text.encode("utf-8"), 0o600)
        manifest_files.append(
            {
                "service": plan.service,
                "path": plan.path,
                "backup_rel": plan.service,
                "original_sha256": plan.original_sha256,
                "migrated_sha256": plan.migrated_sha256,
                "mode": plan.mode,
                "removed_lines": plan.removed_lines,
                "adjusted_lines": plan.adjusted_lines,
            }
        )
    write_manifest(backup_base, backup_dir, backup_id, manifest_files)

    # Phase 2: atomically replace target files (refusing symlinks).
    applied: list[str] = []
    for plan in plans:
        target = root / plan.path.lstrip("/")
        if target.is_symlink():
            raise RuntimeError(f"refusing to overwrite symlink {target}")
        atomic_write_bytes(target, plan.migrated_text.encode("utf-8"), plan.mode)
        applied.append(plan.path)

    clear_rollback_hold(backup_base)
    return {"applied": applied, "backup_id": backup_id, "backup_dir": str(backup_dir)}


def rollback_text_backup(root: Path, backup_base: Path, backup_id: str | None, label: str) -> dict[str, Any]:
    """Restore backed-up service files and record the rollback hold."""
    target_dir, manifest = load_backup_manifest(backup_base, backup_id, label)
    restored, hold_files = restore_manifest_files(root, target_dir, manifest)
    write_rollback_hold(backup_base, manifest.get("backup_id"), files=hold_files)
    return {"backup_id": manifest.get("backup_id"), "restored": restored}
