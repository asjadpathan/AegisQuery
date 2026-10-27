"""Embeddings generation wrapper for AegisQuery.

Uses sentence-transformers/all-MiniLM-L6-v2 (384-dimensional dense vectors) on CPU.
Includes a deterministic fallback embedder for fast offline testing and CI.
"""

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from typing import List

from app.config import get_settings

logger = logging.getLogger(__name__)


class BaseEmbedder(ABC):
    """Abstract interface for dense text embeddings."""

    @abstractmethod
    def embed_query(self, text: str) -> List[float]:
        """Embed a single query string into a 384-dim vector."""
        pass

    @abstractmethod
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a batch of document chunk strings into 384-dim vectors."""
        pass


class DeterministicHashEmbedder(BaseEmbedder):
    """Fast, deterministic 384-dimensional unit-vector generator.

    Useful for offline testing and CI where downloading PyTorch weights is undesirable.
    """

    DIMENSION = 384

    def _hash_to_vector(self, text: str) -> List[float]:
        tokens = text.lower().split()
        vec = [0.0] * self.DIMENSION

        if not tokens:
            return vec

        for token in tokens:
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            for i in range(8):
                idx = (h >> (i * 12)) % self.DIMENSION
                weight = 1.0 if ((h >> (i * 4)) & 1) else -1.0
                vec[idx] += weight

        # L2 normalize
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 1e-9:
            vec = [v / norm for v in vec]
        return vec

    def embed_query(self, text: str) -> List[float]:
        return self._hash_to_vector(text)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._hash_to_vector(t) for t in texts]


class SentenceTransformerEmbedder(BaseEmbedder):
    """Production embedder using sentence-transformers on CPU."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(f"Loading embedding model: {self.model_name}")
                self._model = SentenceTransformer(self.model_name, device="cpu")
            except Exception as exc:
                logger.warning(
                    f"Failed to load SentenceTransformer ({exc}). Falling back to DeterministicHashEmbedder."
                )
                self._model = DeterministicHashEmbedder()
        return self._model

    def embed_query(self, text: str) -> List[float]:
        model = self._get_model()
        if isinstance(model, DeterministicHashEmbedder):
            return model.embed_query(text)
        embedding = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
        return embedding.tolist()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._get_model()
        if isinstance(model, DeterministicHashEmbedder):
            return model.embed_documents(texts)
        embeddings = model.encode(
            texts, convert_to_numpy=True, normalize_embeddings=True, batch_size=32
        )
        return [e.tolist() for e in embeddings]


_CACHED_EMBEDDER = None


def get_embedder(force_hash: bool = False) -> BaseEmbedder:
    """Retrieve shared embedder instance."""
    global _CACHED_EMBEDDER
    if force_hash:
        return DeterministicHashEmbedder()

    if _CACHED_EMBEDDER is None:
        settings = get_settings()
        _CACHED_EMBEDDER = SentenceTransformerEmbedder(settings.embed_model)
    return _CACHED_EMBEDDER
