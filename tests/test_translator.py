import pytest

pytestmark = pytest.mark.legacy_rag

from rag_api.translator import TRANSLATION_CACHE_TTL_SECONDS, detect_language, normalize_whitespace, translate_vi_to_en


class FakeRedis:
    def __init__(self):
        self.store = {}
        self.ttl = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self.store:
            return False
        self.store[key] = value
        self.ttl[key] = ex
        return True


def test_translate_vietnamese_query_preserves_technical_terms():
    result = translate_vi_to_en(" Tìm   kiến trúc RAG cho Hermes Agent dùng Qdrant và Redis ", redis_client=FakeRedis())

    assert result["original_text"].startswith(" Tìm")
    assert result["language"] == "vi"
    assert result["normalized_text_en"] == "find architecture RAG for Hermes Agent using Qdrant and Redis"
    assert {"Hermes Agent", "Qdrant", "Redis", "RAG"}.issubset(set(result["preserved_terms"]))


def test_english_input_returns_original_text():
    text = "Find RAG docs for FastAPI"
    result = translate_vi_to_en(text, redis_client=FakeRedis())

    assert result["language"] == "en"
    assert result["normalized_text_en"] == text
    assert result["translation_status"] == "original"


def test_translation_cache_uses_seven_day_ttl():
    redis = FakeRedis()
    first = translate_vi_to_en("Tìm tài liệu Docker Compose", redis_client=redis)
    second = translate_vi_to_en("Tìm tài liệu Docker Compose", redis_client=redis)

    assert second == first
    assert len(redis.store) == 1
    assert next(iter(redis.ttl.values())) == TRANSLATION_CACHE_TTL_SECONDS


def test_language_detection_and_whitespace_normalization():
    assert normalize_whitespace("a\n\t b") == "a b"
    assert detect_language("Tìm tài liệu") == "vi"
    assert detect_language("Find documentation") == "en"


def test_translate_vi_architecture_query_supports_cross_language_search_terms():
    result = translate_vi_to_en("kiến trúc RAG triển khai API", redis_client=FakeRedis())

    assert result["language"] == "vi", "source violation: Vietnamese query must be identified before retrieval"
    assert "architecture" in result["normalized_text_en"], "source violation: VI query must expose EN architecture term"
    assert "deployment" in result["normalized_text_en"], "source violation: VI query must expose EN deployment term"
