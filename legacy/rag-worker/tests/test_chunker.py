from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from rag_worker.chunker import chunk_file, chunk_text, detect_language


def test_chunk_text_uses_overlap_between_chunks():
    chunks = chunk_text("abcdefghij", max_chars=4, overlap_chars=1)

    assert chunks == ["abcd", "defg", "ghij", "j"], "source violation: chunk overlap changed unexpectedly"


def test_vietnamese_markdown_chunk_is_marked_for_translation(tmp_path):
    path = tmp_path / "docs" / "guide.md"
    path.parent.mkdir()
    chunks = chunk_file(path, "# Kiến trúc\nTài liệu triển khai")

    assert chunks[0].language == "vi", "source violation: Vietnamese docs must be detected"
    assert chunks[0].needs_translation is True, "source violation: Vietnamese docs must be marked for translation"


def test_detect_language_defaults_ascii_to_en():
    assert detect_language("Architecture and deployment") == "en"
