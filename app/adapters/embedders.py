"""Embedding adapters.

HashingEmbedder is the offline fallback: deterministic token hashing into a
fixed-size vector. It captures word overlap, not meaning, so quality is
below a real model - but it keeps demo, tests and evaluation runnable with
zero downloads. OllamaEmbedder is the real path when Ollama is running.
"""

import hashlib
import math

from app.domain.errors import ModelUnavailableError
from app.services.text import tokenize


class HashingEmbedder:
    name = "hashing-fallback"

    def __init__(self, dim: int = 768):
        self.dim = dim

    def embed(self, text: str) -> list:
        vector = [0.0] * self.dim
        for token in tokenize(text):
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


class OllamaEmbedder:
    name = "ollama"

    def __init__(self, base_url: str, model: str, dim: int = 768):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dim = dim

    def embed(self, text: str) -> list:
        import httpx

        try:
            response = httpx.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": text},
                timeout=30,
            )
            response.raise_for_status()
            vector = response.json()["embeddings"][0]
        except Exception as exc:
            raise ModelUnavailableError(f"Ollama embedding unavailable: {exc}")
        if len(vector) != self.dim:
            raise ModelUnavailableError(
                f"Embedding dim {len(vector)} does not match schema dim {self.dim}"
            )
        return vector


class FallbackEmbedder:
    """Try the primary embedder, fall back when the model is unavailable."""

    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback
        self.name = primary.name

    def embed(self, text: str) -> list:
        try:
            return self.primary.embed(text)
        except ModelUnavailableError:
            self.name = self.fallback.name
            return self.fallback.embed(text)
