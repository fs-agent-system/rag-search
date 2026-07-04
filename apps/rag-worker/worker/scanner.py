from pathlib import Path
from typing import Any

from .source_policy import SourcePolicy


def scan_workspace(root: str, policy: SourcePolicy | None = None) -> list[Path]:
    if policy is None:
        return [path for path in Path(root).rglob("*") if path.is_file()]
    return [path for path, _metadata in scan_workspace_with_metadata(root, policy)]


def scan_workspace_with_metadata(root: str, policy: SourcePolicy) -> list[tuple[Path, dict[str, Any]]]:
    return list(policy.iter_allowed_files(root))
