from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from types import SimpleNamespace

from rag_api.context_pack import build_context_pack


def test_context_pack_deduplicates_sources_and_enforces_budget():
    request = SimpleNamespace(role="technical-lead", task="architecture", max_context_tokens=60)
    results = [
        {"path": "docs/ARCHITECTURE.md", "chunk_index": 0, "score": 0.9, "source_type": "architecture", "security_level": "internal", "metadata": {"chunk_id": "a"}, "translated_text": "RAG architecture"},
        {"path": "docs/ARCHITECTURE.md", "chunk_index": 0, "score": 0.8, "source_type": "architecture", "security_level": "internal", "metadata": {"chunk_id": "a"}, "translated_text": "duplicate"},
        {"path": "docs/DEPLOYMENT.md", "chunk_index": 0, "score": 0.7, "source_type": "deployment", "security_level": "internal", "metadata": {"chunk_id": "b"}, "translated_text": "x" * 200},
    ]

    pack = build_context_pack(request, results, "architecture")

    assert len(pack["sources"]) == 1, "source violation: context pack must deduplicate and honor budget"
    assert pack["sources"][0]["path"] == "docs/ARCHITECTURE.md"
    assert "expose_secret" in pack["policy"]["forbidden_actions"], "security violation: context pack must forbid secret exposure"
