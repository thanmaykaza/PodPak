"""Okapi BM25 keyword index (exact-term matching; complements dense retrieval)."""
from __future__ import annotations

import math
from collections import Counter

from .text import tokenize


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.doc_tfs: list[Counter[str]] = []
        self.doc_lens: list[int] = []
        self.df: Counter[str] = Counter()
        self.avgdl = 0.0

    def build(self, texts: list[str]) -> None:
        self.doc_tfs = [Counter(tokenize(t)) for t in texts]
        self.doc_lens = [sum(tf.values()) for tf in self.doc_tfs]
        self.df = Counter()
        for tf in self.doc_tfs:
            self.df.update(tf.keys())
        self.avgdl = (sum(self.doc_lens) / len(self.doc_lens)) if self.doc_lens else 0.0

    def idf(self, term: str) -> float:
        n = len(self.doc_tfs)
        df = self.df.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def score(self, query: str) -> list[float]:
        q = tokenize(query)
        scores = [0.0] * len(self.doc_tfs)
        for term in set(q):
            idf = self.idf(term)
            if idf <= 0:
                continue
            for i, tf in enumerate(self.doc_tfs):
                f = tf.get(term)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self.doc_lens[i] / (self.avgdl or 1))
                scores[i] += idf * f * (self.k1 + 1) / denom
        return scores

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        scores = self.score(query)
        ranked = sorted(((i, s) for i, s in enumerate(scores) if s > 0), key=lambda x: -x[1])
        return ranked[:k]
