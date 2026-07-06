from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from .source_policy import SourcePolicy


IGNORED_DIRECTORIES = {".git", "node_modules", "dist", "build", ".venv", "vendor", "coverage", ".cache"}
IGNORED_FILE_NAMES = {".env"}
IGNORED_FILE_PATTERNS = ("*.pem", "*.key", "*.sqlite", "*.db", "*.zip", "*.tar", "*.tar.gz", "*.tgz", "*.gz", "*.bz2", "*.xz", "*.7z", "*.rar")


def scan_workspace(
    root: str | Path,
    policy: SourcePolicy | None = None,
    *,
    include_patterns: Iterable[str] | None = None,
    exclude_patterns: Iterable[str] | None = None,
) -> list[Path]:
    if policy is None:
        return [path for path, _metadata in iter_workspace_files(root, include_patterns=include_patterns, exclude_patterns=exclude_patterns)]
    return [path for path, _metadata in scan_workspace_with_metadata(root, policy, include_patterns=include_patterns, exclude_patterns=exclude_patterns)]


def scan_workspace_with_metadata(
    root: str | Path,
    policy: SourcePolicy,
    *,
    include_patterns: Iterable[str] | None = None,
    exclude_patterns: Iterable[str] | None = None,
) -> list[tuple[Path, dict[str, Any]]]:
    root_path = Path(root)
    scanned: list[tuple[Path, dict[str, Any]]] = []
    for path, metadata in iter_workspace_files(root_path, include_patterns=include_patterns, exclude_patterns=exclude_patterns):
        decision = policy.evaluate(path, root_path)
        if decision.allowed:
            merged = {**decision.metadata(), **metadata}
            scanned.append((path, merged))
    return scanned


def iter_workspace_files(
    root: str | Path,
    *,
    include_patterns: Iterable[str] | None = None,
    exclude_patterns: Iterable[str] | None = None,
) -> Iterable[tuple[Path, dict[str, Any]]]:
    root_path = Path(root).resolve()
    includes = tuple(include_patterns or ())
    excludes = tuple(exclude_patterns or ())
    for path in root_path.rglob("*"):
        if not path.is_file() or _has_ignored_directory(path, root_path):
            continue
        rel = path.relative_to(root_path).as_posix()
        if _is_ignored_file(path.name) or _matches_any(rel, excludes):
            continue
        if includes and not _matches_any(rel, includes):
            continue
        yield path, {"path": rel, "file_ext": path.suffix.lower()}


def _has_ignored_directory(path: Path, root: Path) -> bool:
    try:
        parts = path.relative_to(root).parts[:-1]
    except ValueError:
        parts = path.parts[:-1]
    return any(part in IGNORED_DIRECTORIES for part in parts)


def _is_ignored_file(name: str) -> bool:
    return name in IGNORED_FILE_NAMES or any(fnmatch(name, pattern) for pattern in IGNORED_FILE_PATTERNS)


def _matches_any(path: str, patterns: Iterable[str]) -> bool:
    posix = PurePosixPath(path)
    expanded: list[str] = []
    for pattern in patterns:
        expanded.append(pattern)
        if pattern.startswith("**/"):
            expanded.append(pattern[3:])
    return any(posix.match(pattern) or fnmatch(path, pattern) for pattern in expanded)
