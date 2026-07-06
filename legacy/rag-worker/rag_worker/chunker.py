from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


SOURCE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".cs", ".gd", ".sql", ".sh"}
CONFIG_EXTENSIONS = {".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".env.example"}
MARKDOWN_EXTENSIONS = {".md", ".mdx"}
VIETNAMESE_RE = re.compile(r"[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    text: str
    chunk_index: int
    kind: str
    heading: str | None = None
    language: str = "unknown"
    needs_translation: bool = False


def chunk_file(path: str | Path, text: str, *, max_chars: int | None = None, overlap_chars: int | None = None) -> list[Chunk]:
    ext = Path(path).suffix.lower()
    if ext in MARKDOWN_EXTENSIONS:
        parts = _chunk_markdown(text, max_chars if max_chars is not None else 5000, overlap_chars if overlap_chars is not None else 500)
        kind = "markdown"
    elif ext in CONFIG_EXTENSIONS or Path(path).name in {"docker-compose.yml", "docker-compose.yaml"}:
        parts = _chunk_config(text, max_chars if max_chars is not None else 3000, overlap_chars if overlap_chars is not None else 200)
        kind = "config"
    else:
        parts = chunk_text(text, max_chars if max_chars is not None else (3000 if ext in SOURCE_EXTENSIONS else 4000), overlap_chars if overlap_chars is not None else 300)
        kind = "source_code" if ext in SOURCE_EXTENSIONS else "text"
    return [Chunk(text=part, chunk_index=index, kind=kind, heading=_heading_for(part), language=detect_language(part), needs_translation=detect_language(part) == "vi") for index, part in enumerate(parts) if part.strip()]


def chunk_text(text: str, max_chars: int = 4000, overlap_chars: int = 400) -> list[str]:
    if not text:
        return []
    chunks: list[str] = []
    step = max(1, max_chars - overlap_chars)
    for start in range(0, len(text), step):
        chunk = text[start:start + max_chars]
        if chunk:
            chunks.append(chunk)
    return chunks


def detect_language(text: str) -> str:
    return "vi" if VIETNAMESE_RE.search(text) else "en"


def _chunk_markdown(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    sections: list[str] = []
    current: list[str] = []
    for line in text.splitlines(keepends=True):
        if line.startswith("#") and current:
            sections.append("".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append("".join(current).strip())
    chunks: list[str] = []
    for section in sections:
        chunks.extend(chunk_text(section, max_chars, overlap_chars) if len(section) > max_chars else [section])
    return chunks


def _chunk_config(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    blocks = re.split(r"\n\s*\n", text.strip())
    chunks: list[str] = []
    current = ""
    for block in blocks:
        candidate = f"{current}\n\n{block}".strip() if current else block
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        if len(block) > max_chars:
            chunks.extend(chunk_text(block, max_chars, overlap_chars))
            current = ""
        else:
            current = block
    if current:
        chunks.append(current)
    return chunks


def _heading_for(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip() or None
    return None
