from abc import ABC, abstractmethod
import hashlib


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


def embed_text(text: str) -> list[float]:
    return embedding_provider.embed_text(text)
