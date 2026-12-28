# PodPak: production-grade RAG service with hybrid search, reranking and cited answers

[![tests](https://github.com/thanmaykaza/PodPak/actions/workflows/ci.yml/badge.svg)](https://github.com/thanmaykaza/PodPak/actions/workflows/ci.yml)

PodPak is a retrieval-augmented generation (RAG) service that ingests documents, retrieves the most relevant passages with hybrid search, reranks them and answers with citations, or says it doesn't know. It runs fully offline by default. API-backed embeddings and LLMs plug in through the same interfaces.

```
                ┌──────────── ingest ────────────┐
 PDF/TXT/MD ──▶ load + clean ──▶ chunk (overlap, headings, PDF pages)
                                   │
                     ┌─────────────┴─────────────┐
                     ▼                           ▼
            embeddings (TF-IDF+LSA          BM25 keyword index
            local, or OpenAI)                     │
                     ▼                           │
            NumPy vector store (cosine)          │
                     └─────────────┬─────────────┘
 query ─▶ validate ─▶ cache? ─▶ vector top-k + BM25 top-k ─▶ Reciprocal Rank Fusion
                                   ─▶ reranker ─▶ grounded generator (cited, can abstain)
                                   ─▶ JSON answer + citations + per-stage timings
```

## Screenshots

| Cited answer | Out-of-scope question (abstains) |
|---|---|
| ![PodPak answering with citations](docs/ui-answer.png) | ![PodPak refusing an out-of-scope question](docs/ui-abstain.png) |

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m podpak.cli build                      # index data/corpus
python -m podpak.cli query "What does the max-age directive do?"
python -m podpak.cli serve                      # API + UI at http://127.0.0.1:8000
pytest -q                                       # tests
python eval/run_eval.py                         # evaluation, writes eval/results.md
```

To use Docker, run `docker compose up --build`. The index is stored in a named volume. The Dockerfile and compose file are included but have **not** been built or run here, because there was no Docker daemon in the development environment.

### API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness + chunk count |
| GET | `/stats` | index info, cache hit/miss, request/error/rate-limit counters, average latency |
| POST | `/query` | `{"query": "...", "mode": "hybrid_rerank", "top_k": 5}` → answer, citations, ranked passages, timings |
| POST | `/ingest` | multipart upload of a .pdf/.txt/.md file; re-indexes |
| POST | `/reindex` | rebuild from `RAG_DATA_DIR` |
| GET | `/` | minimal web UI |

## Configuration

Everything is set through environment variables with the `RAG_` prefix, or a `.env` file. See `.env.example`. The key settings are chunk size and overlap, top-k for each retriever, retrieval mode, providers (`local`/`openai` embeddings; `extractive`/`openai`/`anthropic` generation), rate limit, cache TTL, and query and upload size limits.

## Design decisions

- **Chunking:** split on markdown headings and paragraphs first, then pack into chunks of about 120 tokens with 25 tokens of overlap. Long paragraphs are split on sentence boundaries. Each chunk keeps its heading, and PDF chunks keep their page number for citations. Overlap stops a fact that crosses a chunk boundary from being lost.
- **Hybrid retrieval:** dense vectors catch paraphrases, and BM25 catches exact terms such as `s-maxage`, `0644` or error codes. Their scores aren't comparable, so the two rankings are merged with **Reciprocal Rank Fusion** (k=60) instead of adding scores together.
- **Local embeddings:** without API keys, embeddings are TF-IDF (unigrams + bigrams) projected with a truncated SVD (latent semantic analysis). This is a classical method, not a neural model. It keeps the system runnable and testable offline. `OpenAIEmbedder` implements the same interface.
- **Vector store:** exact cosine search over a NumPy matrix, saved to disk. It is simple, deterministic and fast at this scale, and the `VectorStore` protocol lets pgvector or Qdrant replace it.
- **Reranking:** a deterministic second-stage reranker scores each query–chunk pair on IDF-weighted term coverage, exact bigram matches, term proximity, heading match and dense similarity. The weights were fixed before evaluation. A cross-encoder can replace it behind the same `rerank()` method.
- **Grounded generation:** the default generator only *quotes* sentences from the top chunks, each with a `[n]` citation, so it can't state anything the sources don't say. It **abstains** when the question's key terms are mostly absent from the corpus, or when the evidence covers too little of the question. The LLM generator uses a "sources only, cite [n]" prompt, rejects answers without valid citations, and falls back to the extractive answer on any error.
- **Production concerns:**
  - Input validation with pydantic, query-length and upload-size limits, and file-type checks.
  - Client-supplied file paths are stripped.
  - A per-client token-bucket rate limiter returns 429 with a `Retry-After` header.
  - A TTL+LRU query cache is cleared on every re-index.
  - Structured JSON logs carry a request ID, also returned as `X-Request-ID`.
  - Per-stage timings, plus `/stats` counters.
  - Index persistence with a manifest.
  - The container runs as a non-root user and has a health check.

## Evaluation (measured)

`eval/run_eval.py` runs the 45 answerable and 10 out-of-scope questions in `eval/questions.jsonl` against the sample corpus in `data/corpus`. The corpus is 12 short technical documents written for this project (.md, .txt and a 2-page .pdf), 59 chunks in total.

| Mode | Recall@1 | Recall@3 | Recall@5 | MRR@5 |
|---|---|---|---|---|
| bm25 | 97.8% | 97.8% | 100.0% | 0.983 |
| vector | 97.8% | 100.0% | 100.0% | 0.985 |
| hybrid | 97.8% | 97.8% | 100.0% | 0.983 |
| hybrid_rerank | 97.8% | 100.0% | 100.0% | 0.985 |

- **Answer accuracy** (hybrid + rerank, extractive): 38/45 = 84.4%. An answer counts as correct when it contains the expected facts, cites the expected document and doesn't abstain.
- **Expected source cited:** 95.6%. **False refusals:** 4.4%.
- **Out-of-scope questions correctly refused:** 10/10.
- **Latency:** p50 2.5 ms / p95 3.0 ms in the cloud dev container, and p50 1.3 ms / p95 1.6 ms on a second machine (Linux VM) (275 in-process queries each, cache disabled, single thread).

**Honest caveats:**
- The corpus is small and each document covers a distinct topic, so document-level retrieval is close to saturated, and the retrieval modes barely differ here. A larger corpus with overlapping topics would be needed to show the value of hybrid search and reranking.
- I wrote the questions myself alongside the corpus.
- These numbers are from the first evaluation run, with no tuning against the questions.
- Failures are listed in `eval/results.md`. Most come from the extractive generator choosing a sentence that is relevant but incomplete.
- The OpenAI and Anthropic code paths are implemented but untested, because no API keys were available.

## Tests

`pytest -q` runs the unit and API tests: chunking, tokenization, ingestion (including a corrupt PDF), BM25, RRF, vector-store persistence, embedder save/load, retrieval modes, citation grounding, abstention, PDF page citations, caching, the rate limiter, LLM fallback, and the API's validation, 429 responses, upload and UI.

## Project layout

```
podpak/      config, ingest, chunking, embeddings, vectorstore, bm25, retrieval, rerank, generate, cache, ratelimit, pipeline, api, cli, static/
tests/       pytest suite
data/corpus/ sample documents
eval/        questions.jsonl, run_eval.py, results.md/json
```

## Possible next steps
- A neural embedding model and a cross-encoder reranker.
- pgvector storage.
- Incremental indexing, so new documents don't trigger a full rebuild.
- A larger and harder evaluation set, with an LLM-as-judge validated against human labels.
