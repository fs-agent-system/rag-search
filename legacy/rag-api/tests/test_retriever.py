from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from rag_api.retriever import _deduplicate_chunks, _merge_results, _path_boost, expand_query


def test_expand_query_bridges_vietnamese_deployment_terms():
    expanded = expand_query("triển khai Docker Compose")

    assert "deployment" in expanded and "compose" in expanded, "source violation: VI devops query must expand to EN retrieval terms"


def test_path_boost_prioritizes_design_docs_for_ui_query():
    boost, labels = _path_boost("user flow ui", "user flow ui design", "docs/design/user-flow.md")

    assert boost > 0, "source violation: design query should boost design docs"
    assert "frontend/design" in labels


def test_merge_results_marks_hybrid_overlap_and_keeps_best_score():
    dense = [{"id": "1", "path": "docs/API.md", "chunk_index": 0, "score": 0.5, "metadata": {"chunk_id": "c"}, "score_explanation": {"retrieval_channel": "dense"}}]
    keyword = [{"id": "1", "path": "docs/API.md", "chunk_index": 0, "score": 0.7, "metadata": {"chunk_id": "c"}, "score_explanation": {"retrieval_channel": "keyword"}}]

    merged = _merge_results(dense, keyword)

    assert len(merged) == 1, "source violation: same chunk must merge across retrieval channels"
    assert merged[0]["score"] > 0.7
    assert merged[0]["score_explanation"]["retrieval_channel"] == "dense+keyword"


def test_deduplicate_chunks_uses_path_and_content_hash():
    results = [
        {"path": "a.md", "chunk_index": 0, "metadata": {"content_hash": "same"}},
        {"path": "a.md", "chunk_index": 1, "metadata": {"content_hash": "same"}},
        {"path": "b.md", "chunk_index": 0, "metadata": {"content_hash": "same"}},
    ]

    assert len(_deduplicate_chunks(results)) == 2, "source violation: duplicate chunks must be removed per path/content"
