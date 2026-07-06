from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .config import settings

DEFAULT_RULES: dict[str, Any] = {
    "required_frontmatter": ["id", "type", "status", "owner", "source_refs", "confidence", "last_verified"],
    "allowed_types": ["overview", "architecture", "decision", "role", "module", "workflow", "runbook", "error", "lesson", "skill", "glossary", "query", "external-research"],
    "allowed_statuses": ["draft", "active", "accepted", "deprecated", "stale"],
    "allowed_confidence": ["high", "medium", "low"],
    "stale_after_days": 30,
    "important_types": ["runbook", "architecture", "decision"],
    "secret_denylist": [".env", "*.pem", "*.key", "id_rsa", "PRIVATE KEY", "BEGIN OPENSSH PRIVATE KEY", "api_key=", "access_token=", "refresh_token=", "password=", "DATABASE_URL=", "HERMES_9ROUTER_API_KEY"],
}

SECRET_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|database_url)\s*=\s*[^\s]+",
        r"\b[A-Za-z0-9_]*SECRET[A-Za-z0-9_]*\s*=\s*[^\s]+",
    ]
]
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")


@dataclass
class LintIssue:
    rule_id: str
    severity: str
    path: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"rule_id": self.rule_id, "severity": self.severity, "path": self.path, "message": self.message}


def _brain_root() -> Path:
    return settings.hermes_brain_path


def load_rules() -> dict[str, Any]:
    rules_path = _brain_root() / "lint" / "rules.yaml"
    if not rules_path.exists():
        return DEFAULT_RULES
    loaded = yaml.safe_load(rules_path.read_text(encoding="utf-8")) or {}
    merged = DEFAULT_RULES | loaded
    if "secret_denylists" in loaded and "secret_denylist" not in loaded:
        merged["secret_denylist"] = loaded["secret_denylists"]
    return merged


def _split_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    if not text.startswith("---\n"):
        return None, text, "missing YAML frontmatter block"
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        return None, text, "unterminated YAML frontmatter block"
    try:
        data = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        return None, parts[2], f"invalid YAML frontmatter: {exc}"
    if not isinstance(data, dict):
        return None, parts[2], "frontmatter must be a YAML mapping"
    return data, parts[2], None


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _page_key(path: Path, frontmatter: dict[str, Any] | None) -> str:
    if frontmatter:
        return str(frontmatter.get("id") or frontmatter.get("page_id") or path.stem)
    return path.stem


def lint_wiki(page_id: str | None = None, write_report: bool | None = None) -> dict[str, Any]:
    root = _brain_root()
    wiki_dir = root / "wiki"
    rules = load_rules()
    should_write_report = settings.write_lint_report if write_report is None else write_report
    report_dir = root / ".hermes-runtime" / "lint-reports"
    pages = sorted(wiki_dir.rglob("*.md")) if wiki_dir.exists() else []
    parsed: dict[Path, tuple[dict[str, Any] | None, str, str | None]] = {}
    targets_by_key: dict[str, Path] = {}
    for path in pages:
        parsed[path] = _split_frontmatter(path.read_text(encoding="utf-8"))
        fm = parsed[path][0]
        rel_no_ext = path.relative_to(wiki_dir).with_suffix("").as_posix()
        targets_by_key[rel_no_ext] = path
        targets_by_key[path.stem] = path
        targets_by_key[_page_key(path, fm)] = path
    if page_id:
        pages = [path for path in pages if page_id in {path.stem, path.relative_to(wiki_dir).with_suffix("").as_posix(), _page_key(path, parsed[path][0])}]

    issues: list[LintIssue] = []
    seen_ids: dict[str, Path] = {}
    today = datetime.now(timezone.utc).date()
    for path in pages:
        fm, body, fm_error = parsed[path]
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        if fm_error:
            issues.append(LintIssue("required-frontmatter", "error", rel, fm_error))
            continue
        assert fm is not None
        page_key = _page_key(path, fm)
        if page_key in seen_ids:
            issues.append(LintIssue("duplicate-page-id", "error", rel, f"duplicate page id: {page_key}"))
        seen_ids[page_key] = path
        for field in rules["required_frontmatter"]:
            if field not in fm:
                issues.append(LintIssue(f"required-{field.replace('_', '-')}", "error", rel, f"missing required frontmatter field: {field}"))
        if fm.get("type") not in rules["allowed_types"]:
            issues.append(LintIssue("invalid-page-type", "error", rel, f"invalid type: {fm.get('type')}"))
        if fm.get("confidence") not in rules["allowed_confidence"]:
            issues.append(LintIssue("invalid-confidence", "error", rel, f"invalid confidence: {fm.get('confidence')}"))
        if fm.get("status") != "draft" and not _as_list(fm.get("source_refs")):
            issues.append(LintIssue("required-source-refs", "error", rel, "non-draft page must include source_refs"))
        for link in _as_list(fm.get("related_pages")) + WIKILINK_RE.findall(body):
            target = str(link).strip().strip('"').removeprefix("[[").removesuffix("]]")
            if target and target not in targets_by_key:
                issues.append(LintIssue("broken-wikilink", "warning", rel, f"related page does not exist: {target}"))
        lowered = text.lower()
        for token in rules.get("secret_denylist", []):
            if str(token).replace("*", "").lower() in lowered:
                issues.append(LintIssue("no-secret-pattern", "error", rel, f"secret denylist token matched: {token}"))
                break
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            issues.append(LintIssue("no-secret-pattern", "error", rel, "secret-like assignment or private key marker matched"))
        last_verified = _parse_date(fm.get("last_verified"))
        if fm.get("type") in rules["important_types"] and fm.get("status") in {"active", "accepted"}:
            if last_verified is None:
                issues.append(LintIssue("stale-page", "warning", rel, "important page has invalid last_verified date"))
            elif (today - last_verified).days > int(rules["stale_after_days"]):
                issues.append(LintIssue("stale-page", "warning", rel, f"last_verified is older than {rules['stale_after_days']} days"))

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "error" if any(i.severity == "error" for i in issues) else ("warning" if issues else "ok"),
        "page_id": page_id,
        "summary": {"files_checked": len(pages), "errors": sum(i.severity == "error" for i in issues), "warnings": sum(i.severity == "warning" for i in issues)},
        "issues": [i.as_dict() for i in issues],
    }
    if should_write_report:
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report_path = report_dir / f"wiki-lint-{stamp}.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["report_path"] = report_path.relative_to(root).as_posix()
    else:
        report["report_path"] = None
    return report
