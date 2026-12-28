"""Grounded answer generation with citations.

`ExtractiveGenerator` (default, offline) answers only with sentences copied from the
retrieved chunks, each tagged with a citation, and abstains when the evidence does not
cover the question well enough. Because every sentence is quoted from a source, it cannot
state anything the documents do not say. `LLMGenerator` writes a fluent answer with an
OpenAI or Anthropic model under a strict "use only these sources, cite [n]" prompt; its
citations are validated and it falls back to the extractive answer on any error.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from .bm25 import BM25Index
from .logging_setup import log_event
from .models import ScoredChunk
from .text import split_sentences, tokenize

logger = logging.getLogger(__name__)

ABSTAIN = "I don't know based on the provided documents."


@dataclass
class Answer:
    text: str
    citations: list[dict] = field(default_factory=list)
    abstained: bool = False
    evidence_score: float = 0.0
    generator: str = "extractive"


def _citation(n: int, c: ScoredChunk) -> dict:
    return {
        "n": n,
        "source": c.chunk.source,
        "page": c.chunk.page,
        "heading": c.chunk.heading,
        "chunk_id": c.chunk.chunk_id,
        "score": round(c.score, 4),
    }


class ExtractiveGenerator:
    name = "extractive"

    def __init__(self, bm25: BM25Index, min_evidence: float, max_sentences: int, context_chunks: int = 3, max_oov: float = 0.5):
        self.bm25, self.min_evidence, self.max_sentences, self.context_chunks = bm25, min_evidence, max_sentences, context_chunks
        self.max_oov = max_oov

    def _known(self, q_terms: list[str]) -> list[str]:
        return [t for t in q_terms if self.bm25.df.get(t, 0) > 0]

    def oov_ratio(self, q_terms: list[str]) -> float:
        """IDF-weighted share of question terms that never occur in the corpus."""
        n = len(self.bm25.doc_tfs)
        unseen_idf = __import__("math").log(1 + (n + 0.5) / 0.5)
        w = {t: (self.bm25.idf(t) if self.bm25.df.get(t, 0) else unseen_idf) for t in q_terms}
        total = sum(w.values()) or 1.0
        return sum(v for t, v in w.items() if not self.bm25.df.get(t, 0)) / total

    def _coverage(self, q_terms: list[str], text: str) -> float:
        known = self._known(q_terms)
        if not known:
            return 0.0
        toks = set(tokenize(text))
        idf = {t: max(self.bm25.idf(t), 0.0) for t in known}
        total = sum(idf.values()) or 1.0
        return sum(v for t, v in idf.items() if t in toks) / total

    def generate(self, query: str, chunks: list[ScoredChunk]) -> Answer:
        q_terms = list(dict.fromkeys(tokenize(query)))
        context = chunks[: self.context_chunks]
        if not q_terms or not context:
            return Answer(ABSTAIN, abstained=True)
        oov = self.oov_ratio(q_terms)
        if oov > self.max_oov:  # most of the question is about things the corpus never mentions
            return Answer(ABSTAIN, abstained=True)
        scored = []
        for ci, c in enumerate(context):
            for si, sent in enumerate(split_sentences(c.chunk.text)):
                if len(sent.split()) < 4:
                    continue
                cov = self._coverage(q_terms, sent)
                # prefer sentences from higher-ranked chunks and earlier in the chunk on ties
                scored.append((cov + 0.05 * (len(context) - ci) / len(context), cov, ci, si, sent))
        if not scored:
            return Answer(ABSTAIN, abstained=True)
        scored.sort(key=lambda x: -x[0])
        # Evidence = how much of the question the best chunk covers, combined with best sentence coverage.
        chunk_cov = max(self._coverage(q_terms, c.chunk.text) for c in context)
        evidence = 0.5 * chunk_cov + 0.5 * scored[0][1]
        evidence *= 1.0 - oov  # unknown terms lower confidence
        if evidence < self.min_evidence:
            return Answer(ABSTAIN, abstained=True, evidence_score=round(evidence, 4))
        picked = [s for s in scored if s[1] >= max(0.5 * scored[0][1], 0.15)][: self.max_sentences]
        picked.sort(key=lambda x: (x[2], x[3]))  # keep document order for readability
        used: dict[int, int] = {}
        parts = []
        for _, _, ci, _, sent in picked:
            n = used.setdefault(ci, len(used) + 1)
            parts.append(f"{sent} [{n}]")
        citations = [_citation(n, context[ci]) for ci, n in sorted(used.items(), key=lambda x: x[1])]
        return Answer(" ".join(parts), citations=citations, evidence_score=round(evidence, 4))


PROMPT = """You answer questions using ONLY the numbered sources below.
Rules: cite every claim with [n] using the source numbers; if the sources do not contain the
answer, reply exactly: {abstain}

Sources:
{sources}

Question: {question}
Answer:"""


class LLMGenerator:
    def __init__(self, provider: str, settings, fallback: ExtractiveGenerator):
        self.provider, self.s, self.fallback = provider, settings, fallback
        self.name = provider

    def _call(self, prompt: str) -> str:
        import httpx

        if self.provider == "anthropic":
            if not self.s.anthropic_api_key:
                raise RuntimeError("RAG_ANTHROPIC_API_KEY is not set")
            r = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.s.anthropic_api_key, "anthropic-version": "2023-06-01"},
                json={"model": self.s.anthropic_model, "max_tokens": 400, "messages": [{"role": "user", "content": prompt}]},
                timeout=self.s.llm_timeout_s,
            )
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"])
        if not self.s.openai_api_key:
            raise RuntimeError("RAG_OPENAI_API_KEY is not set")
        r = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.s.openai_api_key}"},
            json={"model": self.s.openai_chat_model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]},
            timeout=self.s.llm_timeout_s,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    def generate(self, query: str, chunks: list[ScoredChunk]) -> Answer:
        context = chunks[: self.fallback.context_chunks]
        if not context:
            return Answer(ABSTAIN, abstained=True, generator=self.name)
        sources = "\n\n".join(f"[{i}] ({c.chunk.source}) {c.chunk.text}" for i, c in enumerate(context, 1))
        try:
            text = self._call(PROMPT.format(abstain=ABSTAIN, sources=sources, question=query)).strip()
        except Exception as exc:
            log_event(logger, "llm call failed; using extractive fallback", logging.WARNING, error=str(exc))
            return self.fallback.generate(query, chunks)
        if ABSTAIN in text:
            return Answer(ABSTAIN, abstained=True, generator=self.name)
        cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(context)})
        if not cited:  # ungrounded output is rejected
            log_event(logger, "llm answer had no valid citations; using extractive fallback", logging.WARNING)
            return self.fallback.generate(query, chunks)
        return Answer(text, citations=[_citation(n, context[n - 1]) for n in cited], generator=self.name)
