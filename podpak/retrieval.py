"""Hybrid retrieval: dense (vector) + sparse (BM25) candidates merged with Reciprocal Rank Fusion."""
from __future__ import annotations

from .bm25 import BM25Index
from .embeddings import Embedder
from .models import ScoredChunk
from .vectorstore import NumpyVectorStore


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """RRF: score(d) = sum over rankings of 1 / (k + rank). Robust to incomparable score scales."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking, start=1):
            fused[idx] = fused.get(idx, 0.0) + 1.0 / (k + rank)
    return sorted(fused.items(), key=lambda x: -x[1])


class HybridRetriever:
    def __init__(self, store: NumpyVectorStore, bm25: BM25Index, embedder: Embedder, settings):
        self.store, self.bm25, self.embedder, self.s = store, bm25, embedder, settings

    def retrieve(self, query: str, mode: str, k: int) -> list[ScoredChunk]:
        vec_hits: list[tuple[int, float]] = []
        kw_hits: list[tuple[int, float]] = []
        qv = None
        if mode in ("vector", "hybrid", "hybrid_rerank"):
            qv = self.embedder.embed([query])[0]
            vec_hits = self.store.search(qv, self.s.top_k_vector)
        if mode in ("bm25", "hybrid", "hybrid_rerank"):
            kw_hits = self.bm25.search(query, self.s.top_k_bm25)

        vec_score = dict(vec_hits)
        kw_score = dict(kw_hits)
        if mode == "vector":
            ranked = vec_hits
        elif mode == "bm25":
            ranked = kw_hits
        else:
            ranked = reciprocal_rank_fusion([[i for i, _ in vec_hits], [i for i, _ in kw_hits]], self.s.rrf_k)

        out = []
        for i, score in ranked[:k]:
            dense = vec_score.get(i)
            if dense is None and qv is not None:
                dense = float(self.store.vectors[i] @ qv)  # dense similarity for keyword-only hits
            out.append(
                ScoredChunk(
                    chunk=self.store.chunks[i],
                    score=float(score),
                    scores={"vector": dense, "bm25": kw_score.get(i), "fused": float(score), "index": i},
                )
            )
        return out
