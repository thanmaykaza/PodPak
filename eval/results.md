# Evaluation results

Corpus: 12 documents, 59 chunks. Questions: 45 answerable, 10 out of scope.

## Retrieval (document-level, top 5)

| Mode | Recall@1 | Recall@3 | Recall@5 | MRR@5 |
|---|---|---|---|---|
| bm25 | 97.8% | 97.8% | 100.0% | 0.983 |
| vector | 97.8% | 100.0% | 100.0% | 0.985 |
| hybrid | 97.8% | 97.8% | 100.0% | 0.983 |
| hybrid_rerank | 97.8% | 100.0% | 100.0% | 0.985 |

## Answers (hybrid_rerank + extractive generator)

- Answer accuracy (expected facts present, expected source cited, not abstained): 38/45 = 84.4%
- Expected source cited: 95.6%
- False refusals on answerable questions: 4.4%
- Correct abstentions on out-of-scope questions: 10/10

## Latency

- p50 1.32 ms, p95 1.55 ms over 275 queries (end-to-end query() in-process, cache disabled, single thread)

## Failures

- How can static files be given long cache lifetimes but still update immediately when they change? (expected http-caching.md; abstained=True): I don't know based on the provided documents.
- Which PostgreSQL index type suits full-text search on tsvector columns? (expected postgres-indexes.md; abstained=False): They are the usual choice for full-text search on tsvector columns, for JSONB containment queries with the @> operator, and for array membership. [1]
- What are the three steps of the TCP handshake? (expected tcp-basics.txt; abstained=False): A TCP connection begins with a three-way handshake. [1]
- Why should a Dockerfile install dependencies before copying the application source? (expected docker-images.md; abstained=False): Because a change invalidates the cache for that layer and every layer after it, Dockerfiles should copy dependency manifests and install dependencies before copying the application source code. [1]
- What is the benefit of a multi-stage Docker build? (expected docker-images.md; abstained=False): A multi-stage build uses several FROM instructions in one Dockerfile. [1]
- Where should a containerized database keep its data? (expected docker-images.md; abstained=True): I don't know based on the provided documents.
- Why is Unicode normalization needed? (expected unicode-utf8.md; abstained=False): Unicode normalization forms such as NFC and NFD convert text to a consistent representation so that string comparison and searching behave correctly. [1]
