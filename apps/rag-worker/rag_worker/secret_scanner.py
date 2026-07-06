from __future__ import annotations

from dataclasses import dataclass
import re


SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bAPI_KEY\b\s*[:=]"),
    re.compile(r"(?i)\bTOKEN\b\s*[:=]"),
    re.compile(r"(?i)\bPASSWORD\b\s*[:=]"),
    re.compile(r"(?i)\bDATABASE_URL\b\s*[:=]"),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\bPRIVATE_KEY\b\s*[:=]"),
)


@dataclass(frozen=True)
class SecretFinding:
    pattern: str
    line_number: int
    line_excerpt: str


def scan_secrets(text: str) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(
                    SecretFinding(
                        pattern=pattern.pattern,
                        line_number=line_number,
                        line_excerpt=line[:160],
                    )
                )
                break
    return findings


def looks_secret(text: str) -> bool:
    return bool(scan_secrets(text))
