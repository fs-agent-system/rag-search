from abc import ABC, abstractmethod
import hashlib
from redis import Redis

from .redis_client import EMBEDDING_CACHE_TTL_SECONDS, RagRedis, get_redis, stable_hash


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_text(self, text: str) -> list[float]:
        raise NotImplementedError


class MockEmbeddingProvider(EmbeddingProvider):
    dimensions = 384

    def embed_text(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return [digest[idx % len(digest)] / 255.0 for idx in range(self.dimensions)]


embedding_provider: EmbeddingProvider = MockEmbeddingProvider()


def embed_text(text: str, *, redis_client: Redis | None = None) -> list[float]:
    key = RagRedis.embedding_key(stable_hash(text))
    cache = RagRedis(redis_client) if redis_client is not None else None
    try:
        cache = cache or get_redis()
        cached = cache.get_json(key)
        if cached is not None:
            return [float(value) for value in cached]
    except Exception:
        cache = None

    vector = embedding_provider.embed_text(text)
    if cache is not None:
        try:
            cache.set_json(key, vector, EMBEDDING_CACHE_TTL_SECONDS)
        except Exception:
            pass
    return vector
