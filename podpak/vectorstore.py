"""A persistent in-process vector store with exact cosine search.

Exact search over a NumPy matrix is fast enough for tens of thousands of chunks and keeps
results reproducible. The `VectorStore` protocol lets this be swapped for pgvector, Qdrant,
etc. without touching retrieval code.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

import numpy as np

from .models import Chunk


class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...
    def search(self, query_vec: np.ndarray, k: int) -> list[tuple[int, float]]: ...


class NumpyVectorStore:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.vectors = np.zeros((0, 0), dtype=np.float32)

    def __len__(self) -> int:
        return len(self.chunks)

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors must have the same length")
        vectors = vectors.astype(np.float32)
        self.vectors = vectors if self.vectors.size == 0 else np.vstack([self.vectors, vectors])
        self.chunks.extend(chunks)

    def search(self, query_vec: np.ndarray, k: int) -> list[tuple[int, float]]:
        if not self.chunks:
            return []
        sims = self.vectors @ query_vec.astype(np.float32).ravel()
        k = min(k, len(sims))
        idx = np.argpartition(-sims, k - 1)[:k]
        idx = idx[np.argsort(-sims[idx])]
        return [(int(i), float(sims[i])) for i in idx]

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        np.save(path / "vectors.npy", self.vectors)
        (path / "chunks.json").write_text(json.dumps([c.to_dict() for c in self.chunks]))

    @classmethod
    def load(cls, path: Path) -> "NumpyVectorStore":
        store = cls()
        store.vectors = np.load(path / "vectors.npy")
        store.chunks = [Chunk(**d) for d in json.loads((path / "chunks.json").read_text())]
        return store
