def embed_text(text: str) -> list[float]:
    # Deterministic placeholder vector for the MVP compose stack.
    seed = sum(ord(ch) for ch in text) or 1
    return [((seed + idx * 31) % 1000) / 1000.0 for idx in range(384)]
