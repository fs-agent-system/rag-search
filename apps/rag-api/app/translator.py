from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path

import yaml

from .config import settings


class TranslatorProvider(ABC):
    @abstractmethod
    def translate_vi_to_en(self, text: str, *, preserve_terms: bool = True) -> dict:
        raise NotImplementedError


@lru_cache(maxsize=1)
def _load_glossary() -> dict:
    path = Path(settings.glossary_path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


class MockTranslatorProvider(TranslatorProvider):
    def translate_vi_to_en(self, text: str, *, preserve_terms: bool = True) -> dict:
        glossary = _load_glossary()
        translated = text
        preserved = [term for term in glossary.get("preserve_terms", []) if preserve_terms and term in text]
        for vi, en in glossary.get("translations", {}).items():
            translated = translated.replace(vi, en)
        return {
            "provider": "mock",
            "source_language": "vi",
            "target_language": "en",
            "original_text": text,
            "translated_text": translated,
            "preserved_terms": preserved,
            "confidence": 0.5 if translated == text else 0.9,
        }


translator_provider: TranslatorProvider = MockTranslatorProvider()


def translate_vi_to_en(text: str, preserve_terms: bool = True) -> dict:
    return translator_provider.translate_vi_to_en(text, preserve_terms=preserve_terms)
