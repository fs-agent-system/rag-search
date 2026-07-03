from pathlib import Path


def scan_workspace(root: str) -> list[Path]:
    return [path for path in Path(root).rglob("*") if path.is_file()]
