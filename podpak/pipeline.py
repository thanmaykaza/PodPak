"""Index building, persistence and the end-to-end query path."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import asdict
from pathlib import Path

from .bm25 import BM25Index
from .cache import TTLCache
from .chunking import chunk_document
from .config import Settings
from .embeddings import LocalLSAEmbedder, make_embedder
from .generate import ExtractiveGenerator, LLMGenerator
from .ingest import load_directory
from .logging_setup import log_event
from .models import Document
from .rerank import LexicalReranker
from .retrieval import HybridRetriever
from .vectorstore import NumpyVectorStore

logger = logging.getLogger(__name__)


class RAGPipeline:
    def __init__(self, settings: Settings):
        self.s = settings
        self.lock = threading.RLock()
        self.cache = TTLCache(settings.cache_max_entries, settings.cache_ttl_s)
        self.store = NumpyVectorStore()
        self.bm25 = BM25Index()
        self.embedder = make_embedder(settings)
        self.documents: dict[str, Document] = {}
        self.version = 0
        self.built_at: float | None = None
        self._wire()

    def _wire(self) -> None:
        self.retriever = HybridRetriever(self.store, self.bm25, self.embedder, self.s)
        self.reranker = LexicalReranker(self.bm25)
        extractive = ExtractiveGenerator(self.bm25, self.s.min_evidence_score, self.s.max_answer_sentences)
        self.generator = extractive if self.s.llm_provider == "extractive" else LLMGenerator(self.s.llm_provider, self.s, extractive)

    # ---------- indexing ----------
    def build(self, docs: list[Document]) -> dict:
        t0 = time.perf_counter()
        with self.lock:
            self.documents = {d.doc_id: d for d in docs}
            chunks = [c for d in docs for c in chunk_document(d, self.s.chunk_size, self.s.chunk_overlap)]
            if not chunks:
                raise ValueError("no chunks produced; ingest at least one non-empty document")
            texts = [f"{c.heading}\n{c.text}" for c in chunks]
            self.embedder = make_embedder(self.s)
            self.embedder.fit(texts)
            store = NumpyVectorStore()
            store.add(chunks, self.embedder.embed(texts))
            bm25 = BM25Index()
            bm25.build(texts)
            self.store, self.bm25 = store, bm25
            self._wire()
            self.version += 1
            self.built_at = time.time()
            self.cache.clear()
        stats = {"documents": len(docs), "chunks": len(chunks), "seconds": round(time.perf_counter() - t0, 3)}
        log_event(logger, "index built", **stats)
        return stats

    def build_from_dir(self, path: Path | None = None) -> dict:
        return self.build(load_directory(path or self.s.data_dir))

    def add_document(self, doc: Document) -> dict:
        """Add/replace one document and rebuild (the local embedder is fitted on the corpus)."""
        with self.lock:
            docs = {d.source: d for d in self.documents.values()}
            docs[doc.source] = doc
            return self.build(list(docs.values()))

    def save(self, path: Path | None = None) -> None:
        path = path or self.s.index_dir
        with self.lock:
            self.store.save(path)
            self.embedder.save(path)
            manifest = {
                "version": self.version,
                "built_at": self.built_at,
                "embedder": self.embedder.name,
                "chunk_size": self.s.chunk_size,
                "chunk_overlap": self.s.chunk_overlap,
                "documents": [{"doc_id": d.doc_id, "source": d.source, "title": d.title} for d in self.documents.values()],
            }
            (path / "manifest.json").write_text(json.dumps(manifest, indent=2))

    def load(self, path: Path | None = None) -> bool:
        path = path or self.s.index_dir
        if not (path / "manifest.json").exists():
            return False
        manifest = json.loads((path / "manifest.json").read_text())
        if manifest["embedder"] != LocalLSAEmbedder.name or self.s.embedding_provider != "local":
            return False  # remote embeddings are recomputed rather than mixing vector spaces
        with self.lock:
            self.store = NumpyVectorStore.load(path)
            self.embedder = LocalLSAEmbedder.load(path)
            self.bm25 = BM25Index()
            self.bm25.build([f"{c.heading}\n{c.text}" for c in self.store.chunks])
            self.documents = {d["doc_id"]: Document(d["doc_id"], d["source"], "", title=d["title"]) for d in manifest["documents"]}
            self.version, self.built_at = manifest["version"], manifest["built_at"]
            self._wire()
            self.cache.clear()
        return True

    # ---------- querying ----------
    def retrieve(self, query: str, mode: str | None = None, top_k: int | None = None):
        mode = mode or self.s.retrieval_mode
        k = top_k or self.s.top_k_rerank
        with self.lock:
            if mode == "hybrid_rerank":
                cands = self.retriever.retrieve(query, "hybrid", max(self.s.top_k_vector, self.s.top_k_bm25))
                return self.reranker.rerank(query, cands, k)
            return self.retriever.retrieve(query, mode, k)

    def query(self, query: str, mode: str | None = None, top_k: int | None = None) -> dict:
        query = " ".join(query.split())
        mode = mode or self.s.retrieval_mode
        key = (query.lower(), mode, top_k, self.version, self.generator.name)
        cached = self.cache.get(key)
        if cached is not None:
            return {**cached, "cached": True}
        timings = {}
        t0 = time.perf_counter()
        hits = self.retrieve(query, mode, top_k)
        timings["retrieve_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        t1 = time.perf_counter()
        answer = self.generator.generate(query, hits)
        timings["generate_ms"] = round((time.perf_counter() - t1) * 1000, 2)
        timings["total_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        result = {
            "query": query,
            "mode": mode,
            "answer": answer.text,
            "abstained": answer.abstained,
            "evidence_score": answer.evidence_score,
            "citations": answer.citations,
            "generator": answer.generator,
            "results": [
                {"rank": r, "source": h.chunk.source, "page": h.chunk.page, "heading": h.chunk.heading,
                 "chunk_id": h.chunk.chunk_id, "score": round(h.score, 4), "text": h.chunk.text}
                for r, h in enumerate(hits, 1)
            ],
            "timings": timings,
            "cached": False,
        }
        self.cache.set(key, result)
        log_event(logger, "query", mode=mode, abstained=answer.abstained, n_results=len(hits), **timings)
        return result

    def stats(self) -> dict:
        return {"documents": len(self.documents), "chunks": len(self.store), "index_version": self.version,
                "built_at": self.built_at, "embedder": self.embedder.name, "generator": self.generator.name,
                "cache": self.cache.stats()}
