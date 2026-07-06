from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from rag_worker.secret_scanner import looks_secret, scan_secrets


def test_scan_secrets_reports_line_and_excerpt_for_failure_messages():
    findings = scan_secrets("safe=1\nAPI_KEY=super-secret\n")

    assert len(findings) == 1, "security violation: API_KEY pattern must be detected"
    assert findings[0].line_number == 2, "security violation: finding must report offending line"
    assert "API_KEY" in findings[0].line_excerpt, "security violation: finding must include safe excerpt"


def test_scan_secrets_detects_private_key_header():
    assert looks_secret("-----BEGIN OPENSSH PRIVATE KEY-----"), "security violation: private keys must be blocked"


def test_scan_secrets_allows_non_secret_documentation():
    assert not looks_secret("Use environment variables configured by your platform."), "security violation: benign docs must not be flagged"
