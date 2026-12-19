"""Shared PAM service-file parser for Ohio's PAM /etc migrations.

One owner for parsing /etc/pam.d rules, rewriting ``[...]`` jump counts,
resolving modules and tracing GDM reachability. Used by ohio-pam-migrate and
ohio-pam-keyring-migrate. Installed to /usr/lib/ohio/python/ by
tuna/migrate-common.bst.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re

from ohio_etc_migrate import is_ignored_filename, resolve_within_root

# Standard PAM security directories searched inside --root when --security-dir
# is not explicitly provided.
STANDARD_SECURITY_DIRS = (
    "usr/lib/x86_64-linux-gnu/security",
    "usr/lib/aarch64-linux-gnu/security",
    "usr/lib64/security",
    "usr/lib/security",
    "lib/x86_64-linux-gnu/security",
    "lib/aarch64-linux-gnu/security",
    "lib64/security",
    "lib/security",
)

PAM_FACILITIES = frozenset({"auth", "account", "password", "session"})
SIMPLE_CONTROLS = frozenset({"required", "requisite", "sufficient", "optional", "include", "substack"})
NON_ENFORCING_ACTIONS = frozenset({"ignore", "ok", "done", "default"})
GDM_ENTRYPOINTS = ("gdm-password", "gdm-autologin", "gdm-fingerprint", "gdm-smartcard", "tuna-lock", "tuna-lock-fingerprint")


@dataclass
class LogicalEntry:
    """One logical entry (comment, blank, or PAM rule) preserving physical text."""

    raw_text: str
    start_line: int
    end_line: int
    kind: str  # "blank", "comment", "rule", "malformed"
    raw_type: str = ""
    facility: str = ""
    optional_if_missing: bool = False
    control: str = ""
    module_path: str = ""
    args: str = ""
    error: str = ""



def discover_security_dirs(root: Path, explicit: list[Path] | None = None) -> list[Path]:
    """Return existing PAM security directories confined to root."""
    candidates: list[Path] = []
    if explicit:
        for item in explicit:
            rel = str(item).lstrip("/")
            candidates.append(root / rel if not item.is_relative_to(root) else item)
    else:
        for rel in STANDARD_SECURITY_DIRS:
            candidates.append(root / rel)
        for parent_rel in ("usr/lib", "lib"):
            parent = root / parent_rel
            if parent.is_dir():
                for sec in sorted(parent.glob("*/security")):
                    candidates.append(sec)

    seen_real: set[Path] = set()
    result: list[Path] = []
    for cand in candidates:
        resolved = resolve_within_root(root, cand)
        if resolved is None or not resolved.is_dir():
            continue
        if resolved not in seen_real:
            seen_real.add(resolved)
            result.append(resolved)
    return result


def security_dirs_have_modules(sec_dirs: list[Path]) -> bool:
    """Guard against treating a partial/unmounted root as missing all PAM modules."""
    for sec in sec_dirs:
        try:
            if any(p.name.endswith(".so") and p.is_file() for p in sec.iterdir()):
                return True
        except OSError:
            continue
    return False


def resolve_module(root: Path, sec_dirs: list[Path], module_path: str) -> bool:
    """Return True if module_path resolves to a regular file inside root."""
    if not module_path:
        return False
    if module_path.startswith("/"):
        variants = [module_path]
        if "$ISA" in module_path:
            variants = [
                module_path.replace("$ISA", isa)
                for isa in ("x86_64-linux-gnu", "aarch64-linux-gnu", "64", "")
            ]
        for variant in variants:
            rel = variant.lstrip("/")
            if not rel:
                continue
            resolved = resolve_within_root(root, root / rel)
            if resolved is not None and resolved.is_file():
                return True
        return False

    for sec in sec_dirs:
        resolved = resolve_within_root(root, sec / module_path)
        if resolved is not None and resolved.is_file():
            return True
    return False


def parse_pam_entries(text: str) -> list[LogicalEntry]:
    """Parse a PAM service file into LogicalEntry records preserving raw text."""
    lines = text.splitlines(keepends=True)
    entries: list[LogicalEntry] = []
    idx = 0
    total = len(lines)

    while idx < total:
        start_line = idx + 1
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            entries.append(LogicalEntry(raw_text=line, start_line=start_line, end_line=start_line, kind="blank"))
            idx += 1
            continue
        if stripped.startswith("#"):
            entries.append(LogicalEntry(raw_text=line, start_line=start_line, end_line=start_line, kind="comment"))
            idx += 1
            continue

        buf = [line]
        cur = idx
        while buf[-1].rstrip("\r\n").endswith("\\") and cur + 1 < total:
            cur += 1
            buf.append(lines[cur])
        end_line = cur + 1
        raw_text = "".join(buf)
        joined = "".join(part.rstrip("\r\n")[:-1] + " " if part.rstrip("\r\n").endswith("\\") else part for part in buf)
        entry = _parse_rule_text(raw_text, joined.strip(), start_line, end_line)
        entries.append(entry)
        idx = cur + 1

    return entries


def _parse_rule_text(raw_text: str, logical: str, start_line: int, end_line: int) -> LogicalEntry:
    tokens = logical.split(None, 1)
    if len(tokens) < 2:
        return LogicalEntry(
            raw_text=raw_text, start_line=start_line, end_line=end_line,
            kind="malformed", error="missing control and module fields",
        )
    raw_type, rest = tokens[0], tokens[1].lstrip()
    optional_if_missing = raw_type.startswith("-")
    facility = raw_type[1:].lower() if optional_if_missing else raw_type.lower()
    if facility not in PAM_FACILITIES:
        return LogicalEntry(
            raw_text=raw_text, start_line=start_line, end_line=end_line,
            kind="malformed", raw_type=raw_type, error=f"unknown PAM facility {raw_type!r}",
        )

    if rest.startswith("["):
        close_idx = rest.find("]")
        if close_idx == -1:
            return LogicalEntry(
                raw_text=raw_text, start_line=start_line, end_line=end_line,
                kind="malformed", raw_type=raw_type, facility=facility,
                optional_if_missing=optional_if_missing, error="unterminated [...] control block",
            )
        control = rest[: close_idx + 1]
        after_ctrl = rest[close_idx + 1 :].lstrip()
    else:
        ctrl_parts = rest.split(None, 1)
        control = ctrl_parts[0]
        if control.lower() not in SIMPLE_CONTROLS:
            return LogicalEntry(
                raw_text=raw_text, start_line=start_line, end_line=end_line,
                kind="malformed", raw_type=raw_type, facility=facility,
                optional_if_missing=optional_if_missing, control=control,
                error=f"unrecognized control keyword {control!r}",
            )
        after_ctrl = ctrl_parts[1].lstrip() if len(ctrl_parts) > 1 else ""

    if not after_ctrl:
        return LogicalEntry(
            raw_text=raw_text, start_line=start_line, end_line=end_line,
            kind="malformed", raw_type=raw_type, facility=facility,
            optional_if_missing=optional_if_missing, control=control,
            error="missing module path",
        )

    mod_parts = after_ctrl.split(None, 1)
    module_path = mod_parts[0]
    args = mod_parts[1] if len(mod_parts) > 1 else ""
    return LogicalEntry(
        raw_text=raw_text,
        start_line=start_line,
        end_line=end_line,
        kind="rule",
        raw_type=raw_type,
        facility=facility,
        optional_if_missing=optional_if_missing,
        control=control,
        module_path=module_path,
        args=args,
    )


def _parse_bracket_tokens(control: str) -> list[tuple[str, str]] | None:
    """Parse `[key=val ...]` into ordered (key, val) pairs, or None if invalid."""
    if not (control.startswith("[") and control.endswith("]")):
        return None
    inner = control[1:-1].strip()
    if not inner:
        return None
    pairs: list[tuple[str, str]] = []
    for item in inner.split():
        if "=" not in item:
            return None
        key, val = item.split("=", 1)
        if not key or not val:
            return None
        pairs.append((key, val))
    return pairs


def _is_non_enforcing_control(control: str) -> bool:
    low = control.lower()
    if low == "optional":
        return True
    pairs = _parse_bracket_tokens(control)
    if pairs is None:
        return False
    for _, val in pairs:
        v = val.lower()
        if v in NON_ENFORCING_ACTIONS:
            continue
        if re.fullmatch(r"\d+", v):
            continue
        return False
    return True


def _is_pure_skip_guard(entry: LogicalEntry) -> bool:
    """Return True if entry is a pam_succeed_if.so bracketed skip-guard with only ignore/jump actions."""
    if os.path.basename(entry.module_path) != "pam_succeed_if.so":
        return False
    pairs = _parse_bracket_tokens(entry.control)
    if pairs is None:
        return False
    has_jump = False
    for _, val in pairs:
        v = val.lower()
        if re.fullmatch(r"\d+", v) and int(v) > 0:
            has_jump = True
        elif v != "ignore":
            return False
    return has_jump


def _rewrite_bracket_jumps(raw_text: str, removed_set: set[int], session_idx: int, session_count: int) -> tuple[str, bool] | None:
    """Adjust integer jumps in raw_text's [...] block for surviving session rules.

    Returns (updated_raw_text, changed) or None if control flow cannot be preserved safely.
    """
    match = re.search(r"\[([^\]]+)\]", raw_text)
    if not match:
        return raw_text, False
    inner = match.group(1)
    tokens = inner.split()
    new_tokens: list[str] = []
    changed = False

    for token in tokens:
        if "=" not in token:
            return None
        key, val = token.split("=", 1)
        if re.fullmatch(r"\d+", val):
            jump = int(val)
            if jump > 0:
                landing = session_idx + 1 + jump
                if landing > session_count:
                    return None
                if landing < session_count and landing in removed_set:
                    return None
                removed_skipped = sum(1 for target in range(session_idx + 1, landing) if target in removed_set)
                if removed_skipped:
                    new_jump = jump - removed_skipped
                    new_val = "ignore" if new_jump == 0 else str(new_jump)
                    new_tokens.append(f"{key}={new_val}")
                    changed = True
                    continue
        new_tokens.append(token)

    if not changed:
        return raw_text, False
    updated = raw_text[: match.start(1)] + " ".join(new_tokens) + raw_text[match.end(1) :]
    return updated, True


def _collect_service_includes(root: Path, pamd_dirs: list[Path], ignored_suffixes: tuple[str, ...]) -> dict[str, set[str]]:
    """Map each PAM service name to services it reaches via include/substack."""
    graph: dict[str, set[str]] = {}
    for pamd in pamd_dirs:
        if not pamd.is_dir():
            continue
        for child in sorted(pamd.iterdir()):
            if is_ignored_filename(child.name, ignored_suffixes):
                continue
            resolved = resolve_within_root(root, child)
            if resolved is None or not resolved.is_file():
                continue
            graph.setdefault(child.name, set())
            try:
                text = resolved.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for entry in parse_pam_entries(text):
                if entry.kind == "rule" and entry.control.lower() in ("include", "substack"):
                    graph[child.name].add(entry.module_path)
    return graph


def _gdm_reachability(graph: dict[str, set[str]]) -> dict[str, list[str]]:
    """Return {service: [gdm_entrypoint -> ... -> service]} for services reached from GDM."""
    reached: dict[str, list[str]] = {}
    for entry in GDM_ENTRYPOINTS:
        if entry not in graph:
            continue
        queue: list[tuple[str, list[str]]] = [(entry, [entry])]
        seen: set[str] = {entry}
        while queue:
            node, chain = queue.pop(0)
            reached.setdefault(node, [])
            path_str = " -> ".join(chain)
            if path_str not in reached[node]:
                reached[node].append(path_str)
            for nxt in sorted(graph.get(node, ())):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append((nxt, [*chain, nxt]))
    return reached
