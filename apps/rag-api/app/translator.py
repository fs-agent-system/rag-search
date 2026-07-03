import yaml

from .config import settings


def _load_glossary() -> dict:
    try:
        with open(settings.glossary_path, "r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except FileNotFoundError:
        return {}


def translate_vi_to_en(text: str) -> dict:
    glossary = _load_glossary()
    translated = text
    preserved = [term for term in glossary.get("preserve_terms", []) if term in text]
    for vi, en in glossary.get("translations", {}).items():
        translated = translated.replace(vi, en)
    return {
        "source_language": "vi",
        "target_language": "en",
        "original_text": text,
        "translated_text": translated,
        "preserved_terms": preserved,
        "confidence": 0.5 if translated == text else 0.9,
    }
