from __future__ import annotations

from abc import ABC, abstractmethod
import hashlib
import json
from functools import lru_cache
from pathlib import Path
import re
from typing import Any

from redis import Redis
import yaml

from .config import settings

TRANSLATION_CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
_CACHE_PREFIX = "rag:translation:"
_VI_CHAR_PATTERN = re.compile(r"[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", re.IGNORECASE)

_DEFAULT_TRANSLATIONS = {
    "tìm": "find",
    "dùng": "using",
    "và": "and",
    "cho": "for",
    "của": "of",
    "với": "with",
    "tài liệu": "documentation",
    "nguồn": "source",
    "đoạn": "chunk",
    "truy vấn": "query",
    "kiến trúc": "architecture",
    "hệ thống": "system",
}


class TranslatorProvider(ABC):
    @abstractmethod
    def translate_vi_to_en(self, text: str, *, preserve_terms: bool = True) -> str:
        raise NotImplementedError


@lru_cache(maxsize=1)
def _load_glossary() -> dict[str, Any]:
    path = Path(settings.glossary_path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def detect_language(text: str) -> str:
    normalized = normalize_whitespace(text)
    if not normalized:
        return "unknown"
    lowered = normalized.lower()
    vi_markers = {" và ", " của ", " cho ", " dùng ", " tìm ", " tài liệu ", " triển khai ", " kiến trúc ", " ngữ cảnh ", " nhiệm vụ "}
    if _VI_CHAR_PATTERN.search(lowered) or any(marker in f" {lowered} " for marker in vi_markers):
        return "vi"
    return "en"


def _preserved_terms(text: str, preserve_terms: bool = True) -> list[str]:
    if not preserve_terms:
        return []
    terms = _load_glossary().get("preserve_terms", []) or []
    return sorted([term for term in terms if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text)], key=len, reverse=True)


def _translation_map() -> dict[str, str]:
    glossary = _load_glossary()
    translations = dict(_DEFAULT_TRANSLATIONS)
    translations.update(glossary.get("translations", {}) or {})
    return dict(sorted(translations.items(), key=lambda item: len(item[0]), reverse=True))


class MockTranslatorProvider(TranslatorProvider):
    """Deterministic MVP provider; replace with an LLM/local/API adapter later."""

    def translate_vi_to_en(self, text: str, *, preserve_terms: bool = True) -> str:
        translated = text
        placeholders: dict[str, str] = {}
        for index, term in enumerate(_preserved_terms(text, preserve_terms)):
            token = f"__RAG_TERM_{index}__"
            placeholders[token] = term
            translated = re.sub(rf"(?<!\w){re.escape(term)}(?!\w)", token, translated)

        for vi, en in _translation_map().items():
            translated = re.sub(re.escape(vi), en, translated, flags=re.IGNORECASE)

        for token, term in placeholders.items():
            translated = translated.replace(token, term)
        return normalize_whitespace(translated)


translator_provider: TranslatorProvider = MockTranslatorProvider()


def _cache_key(text: str, preserve_terms: bool) -> str:
    digest = hashlib.sha256(json.dumps({"text": text, "preserve_terms": preserve_terms}, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return f"{_CACHE_PREFIX}{digest}"


def _redis_client(redis_client: Redis | None = None) -> Redis | None:
    if redis_client is not None:
        return redis_client
    try:
        return Redis.from_url(settings.redis_url, socket_connect_timeout=settings.request_timeout_seconds, socket_timeout=settings.request_timeout_seconds)
    except Exception:
        return None


def _read_cache(client: Redis | None, key: str) -> dict[str, Any] | None:
    if client is None:
        return None
    try:
        raw = client.get(key)
        if raw is None:
            return None
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    except Exception:
        return None


def _write_cache(client: Redis | None, key: str, payload: dict[str, Any]) -> None:
    if client is None:
        return
    try:
        client.set(key, json.dumps(payload, ensure_ascii=False), ex=TRANSLATION_CACHE_TTL_SECONDS)
    except Exception:
        return


def translate_vi_to_en(text: str, preserve_terms: bool = True, *, redis_client: Redis | None = None) -> dict[str, Any]:
    original_text = text
    normalized_text = normalize_whitespace(text)
    language = detect_language(normalized_text)
    preserved_terms = _preserved_terms(normalized_text, preserve_terms)
    key = _cache_key(normalized_text, preserve_terms)
    client = _redis_client(redis_client)
    cached = _read_cache(client, key)
    if cached is not None:
        return cached

    if language == "vi":
        normalized_text_en = translator_provider.translate_vi_to_en(normalized_text, preserve_terms=preserve_terms)
        status = "translated" if normalized_text_en != normalized_text else "unchanged"
    else:
        normalized_text_en = original_text if language == "en" else normalized_text
        status = "original" if language == "en" else "unknown_language"

    result = {
        "provider": "mock",
        "source_language": language,
        "target_language": "en",
        "original_text": original_text,
        "normalized_text_en": normalized_text_en,
        "language": language,
        "translation_status": status,
        "preserved_terms": preserved_terms,
        "translated_text": normalized_text_en,
    }
    _write_cache(client, key, result)
    return result
