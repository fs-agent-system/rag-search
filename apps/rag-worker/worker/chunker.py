def chunk_text(text: str, max_chars: int = 4000, overlap_chars: int = 400) -> list[str]:
    chunks = []
    step = max(1, max_chars - overlap_chars)
    for start in range(0, len(text), step):
        chunks.append(text[start:start + max_chars])
    return chunks
