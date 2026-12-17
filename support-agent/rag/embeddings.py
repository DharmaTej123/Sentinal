from __future__ import annotations
import hashlib, math, re
from abc import ABC, abstractmethod
from db.models import EMBEDDING_DIM

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalHashEmbedder(EmbeddingProvider):
    def __init__(self, dim: int = EMBEDDING_DIM):
        self.dim = dim

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class VoyageEmbedder(EmbeddingProvider):
    def __init__(self, model: str = "voyage-3-lite"):
        import voyageai
        self._client = voyageai.Client()
        self.model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        result = self._client.embed(texts, model=self.model, input_type="document")
        return result.embeddings


def get_embedder() -> EmbeddingProvider:
    from core.config import settings
    if settings.VOYAGE_API_KEY:
        return VoyageEmbedder()
    print("[embeddings] No VOYAGE_API_KEY -- using LocalHashEmbedder (dev-only, not real semantics).")
    return LocalHashEmbedder()
