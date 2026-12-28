"""Second-stage reranking of retrieved candidates.

`LexicalReranker` is an offline, deterministic reranker that scores each (query, chunk)
pair on features a first-stage retriever cannot see jointly: IDF-weighted query-term
coverage, exact phrase (bigram) matches, how tightly the matched terms cluster
(proximity), whether the section heading matches, and dense similarity. Feature weights
were fixed before running the evaluation. A cross-encoder model can replace it behind
the same `rerank` interface.
"""
from __future__ import annotations

from .bm25 import BM25Index
from .models import ScoredChunk
from .text import tokenize

WEIGHTS = {"coverage": 0.40, "phrase": 0.15, "proximity": 0.15, "heading": 0.10, "dense": 0.20}


def _min_window(tokens: list[str], terms: set[str]) -> int | None:
    """Length of the shortest token window containing every term in `terms` (None if impossible)."""
    if not terms:
        return None
    need, have, best, left = len(terms), {}, None, 0
    for right, tok in enumerate(tokens):
        if tok in terms:
            have[tok] = have.get(tok, 0) + 1
        while len(have) == need:
            span = right - left + 1
            best = span if best is None or span < best else best
            lt = tokens[left]
            if lt in have:
                have[lt] -= 1
                if have[lt] == 0:
                    del have[lt]
            left += 1
    return best


class LexicalReranker:
    def __init__(self, bm25: BM25Index):
        self.bm25 = bm25

    def features(self, query: str, cand: ScoredChunk) -> dict[str, float]:
        q = list(dict.fromkeys(tokenize(query)))
        toks = tokenize(cand.chunk.text)
        tokset = set(toks)
        idf = {t: max(self.bm25.idf(t), 0.0) for t in q}
        total = sum(idf.values()) or 1.0
        matched = {t for t in q if t in tokset}
        coverage = sum(idf[t] for t in matched) / total
        qbigrams = set(zip(q, q[1:]))
        phrase = (len(qbigrams & set(zip(toks, toks[1:]))) / len(qbigrams)) if qbigrams else 0.0
        win = _min_window(toks, matched) if len(matched) >= 2 else None
        proximity = (len(matched) / win) if win else (1.0 if len(matched) == 1 else 0.0)
        hset = set(tokenize(cand.chunk.heading))
        heading = sum(idf[t] for t in q if t in hset) / total
        dense = max(cand.scores.get("vector") or 0.0, 0.0)
        return {"coverage": coverage, "phrase": phrase, "proximity": min(proximity, 1.0), "heading": heading, "dense": dense}

    def rerank(self, query: str, cands: list[ScoredChunk], k: int) -> list[ScoredChunk]:
        for c in cands:
            f = self.features(query, c)
            c.scores["rerank_features"] = {n: round(v, 4) for n, v in f.items()}
            c.score = sum(WEIGHTS[n] * v for n, v in f.items())
            c.scores["rerank"] = round(c.score, 4)
        return sorted(cands, key=lambda c: -c.score)[:k]
