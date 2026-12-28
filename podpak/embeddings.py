"""Embedding providers behind one interface.

`LocalLSAEmbedder` runs fully offline: TF-IDF weighting followed by a truncated SVD
(latent semantic analysis) projects text into a dense space where documents that share
related vocabulary end up close together even without exact term overlap. It is a
classical technique, not a neural model; swap in `OpenAIEmbedder` (or any class with
the same methods) for higher-quality semantic vectors when an API key is available.
"""
from __future__ import annotations

import json
import logging
import math
from collections import Counter
from pathlib import Path
from typing import Protocol

import numpy as np

from .text import tokenize

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str

    def fit(self, texts: list[str]) -> None: ...
    def embed(self, texts: list[str]) -> np.ndarray: ...
    def save(self, path: Path) -> None: ...


def _l2(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=-1, keepdims=True)
    norms[norms == 0] = 1.0
    return x / norms


class LocalLSAEmbedder:
    name = "local-tfidf-lsa"

    def __init__(self, dim: int = 256):
        self.dim = dim
        self.vocab: dict[str, int] = {}
        self.idf: np.ndarray | None = None
        self.components: np.ndarray | None = None  # (vocab, k)

    def _features(self, text: str) -> list[str]:
        toks = tokenize(text)
        return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]

    def _tfidf(self, texts: list[str]) -> np.ndarray:
        assert self.idf is not None
        m = np.zeros((len(texts), len(self.vocab)), dtype=np.float32)
        for i, t in enumerate(texts):
            for term, c in Counter(self._features(t)).items():
                j = self.vocab.get(term)
                if j is not None:
                    m[i, j] = (1.0 + math.log(c)) * self.idf[j]
        return _l2(m)

    def fit(self, texts: list[str]) -> None:
        df: Counter[str] = Counter()
        for t in texts:
            df.update(set(self._features(t)))
        n = len(texts)
        # drop terms seen once in the whole corpus only if corpus is large; keep all for small corpora
        terms = sorted(t for t, c in df.items() if c >= (2 if n > 500 else 1))
        self.vocab = {t: i for i, t in enumerate(terms)}
        self.idf = np.array([math.log((1 + n) / (1 + df[t])) + 1.0 for t in terms], dtype=np.float32)
        x = self._tfidf(texts)
        k = max(1, min(self.dim, x.shape[0] - 1, x.shape[1] - 1))
        # SVD of the document-term matrix; right singular vectors span the latent "topic" space.
        _, _, vt = np.linalg.svd(x, full_matrices=False)
        self.components = vt[:k].T.astype(np.float32)
        logger.info("fitted local embedder", extra={"extra_fields": {"vocab": len(terms), "dim": k, "docs": n}})

    def embed(self, texts: list[str]) -> np.ndarray:
        if self.components is None:
            raise RuntimeError("embedder is not fitted")
        return _l2(self._tfidf(texts) @ self.components)

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        (path / "embedder.json").write_text(json.dumps({"name": self.name, "dim": self.dim, "vocab": self.vocab}))
        np.savez_compressed(path / "embedder.npz", idf=self.idf, components=self.components)

    @classmethod
    def load(cls, path: Path) -> "LocalLSAEmbedder":
        meta = json.loads((path / "embedder.json").read_text())
        arrs = np.load(path / "embedder.npz")
        obj = cls(dim=meta["dim"])
        obj.vocab, obj.idf, obj.components = meta["vocab"], arrs["idf"], arrs["components"]
        return obj


class OpenAIEmbedder:
    """Remote embeddings (needs RAG_OPENAI_API_KEY). Not exercised in the offline eval."""

    name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float = 30.0):
        if not api_key:
            raise ValueError("RAG_OPENAI_API_KEY is required for the openai embedding provider")
        self.api_key, self.model, self.timeout = api_key, model, timeout

    def fit(self, texts: list[str]) -> None:  # nothing to fit
        return None

    def embed(self, texts: list[str]) -> np.ndarray:
        import httpx

        out: list[list[float]] = []
        for i in range(0, len(texts), 64):
            r = httpx.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": texts[i : i + 64]},
                timeout=self.timeout,
            )
            r.raise_for_status()
            out.extend(d["embedding"] for d in r.json()["data"])
        return _l2(np.array(out, dtype=np.float32))

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        (path / "embedder.json").write_text(json.dumps({"name": self.name, "model": self.model}))


def make_embedder(settings) -> Embedder:
    if settings.embedding_provider == "openai":
        return OpenAIEmbedder(settings.openai_api_key or "", settings.openai_embedding_model, settings.llm_timeout_s)
    return LocalLSAEmbedder(dim=settings.embedding_dim)
