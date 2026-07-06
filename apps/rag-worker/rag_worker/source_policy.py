from __future__ import annotations

from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from typing import Any, Iterable



DEFAULT_SOURCE_TYPE = "unknown"
DEFAULT_SECURITY_LEVEL = "internal"
DEFAULT_TAGS = ("unclassified", "default_safe")


@dataclass(frozen=True)
class SourcePolicyDecision:
    allowed: bool
    path: str
    file_ext: str
    source_type: str | None = None
    security_level: str | None = None
    role_scopes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    rule_index: int | None = None

    @property
    def denied(self) -> bool:
        return not self.allowed

    def metadata(self) -> dict[str, Any]:
        if not self.allowed:
            raise ValueError("Denied sources do not have chunk/embed metadata")
        if not self.source_type or not self.security_level:
            raise ValueError("Allowed sources must include source_type and security_level")
        return {
            "source_type": self.source_type,
            "security_level": self.security_level,
            "role_scopes": self.role_scopes,
            "path": self.path,
            "file_ext": self.file_ext,
            "tags": self.tags,
        }


class SourcePolicy:
    def __init__(self, rules: Iterable[dict[str, Any]], role_scopes_by_type: dict[str, list[str]] | None = None):
        self.rules = list(rules)
        self.role_scopes_by_type = role_scopes_by_type or {}

    @classmethod
    def from_file(cls, policy_path: str | Path, role_policy_path: str | Path | None = None) -> "SourcePolicy":
        raw_policy = _load_policy_yaml(policy_path)
        return cls(raw_policy.get("rules", []), _load_role_scopes(role_policy_path))

    def evaluate(self, path: str | Path, root: str | Path | None = None) -> SourcePolicyDecision:
        rel_path = _relative_posix_path(path, root)
        file_ext = Path(rel_path).suffix.lower()

        for index, rule in enumerate(self.rules):
            match = rule.get("match", {})
            path_glob = match.get("path_glob")
            if path_glob and not _matches_path_glob(rel_path, path_glob):
                continue

            action = rule.get("action", "allow")
            source_type = rule.get("source_type")
            security_level = rule.get("security_level")
            tags = _tags_for(rel_path, source_type, rule.get("tags"))

            if action == "deny":
                return SourcePolicyDecision(
                    allowed=False,
                    path=rel_path,
                    file_ext=file_ext,
                    source_type=source_type,
                    security_level=security_level,
                    tags=tags,
                    rule_index=index,
                )

            source_type = source_type or DEFAULT_SOURCE_TYPE
            security_level = security_level or DEFAULT_SECURITY_LEVEL
            return SourcePolicyDecision(
                allowed=True,
                path=rel_path,
                file_ext=file_ext,
                source_type=source_type,
                security_level=security_level,
                role_scopes=self.role_scopes_by_type.get(source_type, []),
                tags=tags,
                rule_index=index,
            )

        return SourcePolicyDecision(
            allowed=True,
            path=rel_path,
            file_ext=file_ext,
            source_type=DEFAULT_SOURCE_TYPE,
            security_level=DEFAULT_SECURITY_LEVEL,
            role_scopes=self.role_scopes_by_type.get(DEFAULT_SOURCE_TYPE, []),
            tags=list(DEFAULT_TAGS),
        )

    def metadata_for(self, path: str | Path, root: str | Path | None = None) -> dict[str, Any] | None:
        decision = self.evaluate(path, root)
        return decision.metadata() if decision.allowed else None

    def iter_allowed_files(self, root: str | Path) -> Iterable[tuple[Path, dict[str, Any]]]:
        root_path = Path(root)
        for path in root_path.rglob("*"):
            if not path.is_file():
                continue
            decision = self.evaluate(path, root_path)
            if decision.allowed:
                yield path, decision.metadata()


def _load_role_scopes(role_policy_path: str | Path | None) -> dict[str, list[str]]:
    if not role_policy_path or not Path(role_policy_path).exists():
        return {}
    raw_policy = _load_policy_yaml(role_policy_path)

    scopes: dict[str, list[str]] = {}
    for role, policy in (raw_policy.get("roles", {}) or {}).items():
        denied = set(policy.get("denied_source_types", []))
        for source_type in policy.get("allowed_source_types", []) or []:
            if source_type in denied:
                continue
            scopes.setdefault(source_type, []).append(role)
    return {source_type: sorted(roles) for source_type, roles in scopes.items()}


def _relative_posix_path(path: str | Path, root: str | Path | None = None) -> str:
    path_obj = Path(path)
    if root is not None:
        try:
            path_obj = path_obj.resolve().relative_to(Path(root).resolve())
        except ValueError:
            pass
    rel_path = path_obj.as_posix()
    while rel_path.startswith("./"):
        rel_path = rel_path[2:]
    return rel_path


def _matches_path_glob(path: str, pattern: str) -> bool:
    while pattern.startswith("./"):
        pattern = pattern[2:]
    candidates = {path, f"/{path}"}
    if "/" not in path:
        candidates.add(f"x/{path}")
    patterns = {pattern}
    if pattern.startswith("**/"):
        patterns.add(pattern[3:])
        patterns.add("*/" + pattern[3:])
    patterns.add(pattern.replace("/**/", "/"))
    return any(
        PurePosixPath(candidate.lstrip("/")).match(candidate_pattern)
        or fnmatch(candidate.lstrip("/"), candidate_pattern)
        or fnmatch(candidate, candidate_pattern)
        for candidate in candidates
        for candidate_pattern in patterns
    )


def _tags_for(path: str, source_type: str | None, configured_tags: Iterable[str] | None = None) -> list[str]:
    tags = set(configured_tags or [])
    if source_type:
        tags.add(source_type)
    suffix = Path(path).suffix.lower().lstrip(".")
    if suffix:
        tags.add(suffix)
    parts = set(PurePosixPath(path).parts)
    for folder in ("docs", "design", "client", "migrations", "nginx"):
        if folder in parts:
            tags.add(folder)
    if "docker-compose" in PurePosixPath(path).name:
        tags.add("docker")
        tags.add("compose")
    if not tags:
        tags.update(DEFAULT_TAGS)
    return sorted(tags)


def _load_policy_yaml(policy_path: str | Path) -> dict[str, Any]:
    """Load the repository policy YAML subset without reading any source files.

    The worker image declares PyYAML as a runtime dependency, but keeping this
    parser local makes policy enforcement testable in stripped-down CI images.
    It intentionally supports only the policy shapes used in config/*.yml.
    """
    lines = Path(policy_path).read_text(encoding="utf-8").splitlines()
    if any(line.startswith("rules:") for line in lines):
        return {"rules": _parse_source_rules(lines)}
    if any(line.startswith("roles:") for line in lines):
        return {"roles": _parse_roles(lines)}
    return {}


def _parse_source_rules(lines: list[str]) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line == "rules:":
            continue
        if line.startswith("- "):
            if current is not None:
                rules.append(current)
            current = {}
            line = line[2:].strip()
        if current is None or ":" not in line:
            continue
        key, value = line.split(":", 1)
        current[key.strip()] = _parse_scalar(value.strip())
    if current is not None:
        rules.append(current)
    return rules


def _parse_roles(lines: list[str]) -> dict[str, dict[str, Any]]:
    roles: dict[str, dict[str, Any]] = {}
    current_role: str | None = None
    for raw_line in lines:
        if not raw_line.strip() or raw_line.strip() == "roles:":
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 2 and line.endswith(":"):
            current_role = line[:-1]
            roles[current_role] = {}
        elif indent >= 4 and current_role and ":" in line:
            key, value = line.split(":", 1)
            roles[current_role][key.strip()] = _parse_scalar(value.strip())
    return roles


def _parse_scalar(value: str) -> Any:
    if value.startswith("{") and value.endswith("}"):
        body = value[1:-1].strip()
        result: dict[str, Any] = {}
        if body:
            for item in body.split(","):
                key, item_value = item.split(":", 1)
                result[key.strip()] = _parse_scalar(item_value.strip())
        return result
    if value.startswith("[") and value.endswith("]"):
        body = value[1:-1].strip()
        return [item.strip().strip('"\'') for item in body.split(",") if item.strip()]
    if value.isdigit():
        return int(value)
    return value.strip('"\'')
