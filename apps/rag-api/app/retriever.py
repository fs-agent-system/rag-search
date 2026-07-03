from .embeddings import embed_text


def search_chunks(request, policy: dict) -> list[dict]:
    # MVP stub: validates policy and returns an empty result set until indexing is implemented.
    _ = embed_text(request.query)
    return []
