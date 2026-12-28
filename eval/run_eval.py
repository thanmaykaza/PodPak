"""Offline evaluation: retrieval quality per mode, answer accuracy, abstention and latency.

Usage: python eval/run_eval.py  (writes eval/results.json and eval/results.md)
The questions were written alongside the corpus and fixed before the first evaluation run.
"""
from __future__ import annotations

import json
import logging
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from podpak.config import Settings  # noqa: E402
from podpak.pipeline import RAGPipeline  # noqa: E402

MODES = ["bm25", "vector", "hybrid", "hybrid_rerank"]


def main() -> None:
    logging.disable(logging.CRITICAL)
    questions = [json.loads(l) for l in (ROOT / "eval" / "questions.jsonl").read_text().splitlines() if l.strip()]
    answerable = [q for q in questions if q["source"]]
    unanswerable = [q for q in questions if not q["source"]]
    s = Settings(data_dir=ROOT / "data" / "corpus", index_dir=ROOT / "index", cache_ttl_s=0, _env_file=None)
    rag = RAGPipeline(s)
    build = rag.build_from_dir()

    retrieval = {}
    for mode in MODES:
        r1 = r3 = r5 = 0
        rr = 0.0
        for q in answerable:
            hits = rag.retrieve(q["q"], mode, 5)
            sources = [h.chunk.source for h in hits]
            rank = next((i for i, src in enumerate(sources, 1) if src == q["source"]), None)
            r1 += rank == 1
            r3 += rank is not None and rank <= 3
            r5 += rank is not None
            rr += 1 / rank if rank else 0
        n = len(answerable)
        retrieval[mode] = {"recall@1": r1 / n, "recall@3": r3 / n, "recall@5": r5 / n, "mrr@5": rr / n}

    correct = cited_ok = false_refusals = 0
    failures = []
    for q in answerable:
        res = rag.query(q["q"], "hybrid_rerank")
        ans = res["answer"].lower()
        has_kw = all(k.lower() in ans for k in q["keywords"])
        cites = {c["source"] for c in res["citations"]}
        ok = (not res["abstained"]) and has_kw and q["source"] in cites
        correct += ok
        cited_ok += q["source"] in cites
        false_refusals += res["abstained"]
        if not ok:
            failures.append({"q": q["q"], "expected": q["source"], "abstained": res["abstained"], "answer": res["answer"][:200]})
    abstained_ok = sum(rag.query(q["q"], "hybrid_rerank")["abstained"] for q in unanswerable)

    lat = []
    for _ in range(5):
        for q in questions:
            t0 = time.perf_counter()
            rag.query(q["q"], "hybrid_rerank")
            lat.append((time.perf_counter() - t0) * 1000)
    lat.sort()
    result = {
        "corpus": {"documents": build["documents"], "chunks": build["chunks"]},
        "questions": {"answerable": len(answerable), "unanswerable": len(unanswerable)},
        "retrieval": retrieval,
        "answers": {
            "accuracy": correct / len(answerable),
            "correct": correct,
            "cited_expected_source": cited_ok / len(answerable),
            "false_refusal_rate": false_refusals / len(answerable),
            "abstention_accuracy_unanswerable": abstained_ok / len(unanswerable),
            "abstained_correctly": abstained_ok,
        },
        "latency_ms": {
            "queries_timed": len(lat),
            "p50": round(statistics.median(lat), 2),
            "p95": round(lat[int(0.95 * (len(lat) - 1))], 2),
            "note": "end-to-end query() in-process, cache disabled, single thread",
        },
        "failures": failures,
    }
    (ROOT / "eval" / "results.json").write_text(json.dumps(result, indent=2))
    md = ["# Evaluation results", "",
          f"Corpus: {build['documents']} documents, {build['chunks']} chunks. Questions: {len(answerable)} answerable, {len(unanswerable)} out of scope.", "",
          "## Retrieval (document-level, top 5)", "", "| Mode | Recall@1 | Recall@3 | Recall@5 | MRR@5 |", "|---|---|---|---|---|"]
    for m, v in retrieval.items():
        md.append(f"| {m} | {v['recall@1']:.1%} | {v['recall@3']:.1%} | {v['recall@5']:.1%} | {v['mrr@5']:.3f} |")
    a = result["answers"]
    md += ["", "## Answers (hybrid_rerank + extractive generator)", "",
           f"- Answer accuracy (expected facts present, expected source cited, not abstained): {a['correct']}/{len(answerable)} = {a['accuracy']:.1%}",
           f"- Expected source cited: {a['cited_expected_source']:.1%}",
           f"- False refusals on answerable questions: {a['false_refusal_rate']:.1%}",
           f"- Correct abstentions on out-of-scope questions: {a['abstained_correctly']}/{len(unanswerable)}", "",
           "## Latency", "", f"- p50 {result['latency_ms']['p50']} ms, p95 {result['latency_ms']['p95']} ms over {len(lat)} queries ({result['latency_ms']['note']})", "",
           "## Failures", ""]
    md += [f"- {f['q']} (expected {f['expected']}; abstained={f['abstained']}): {f['answer']}" for f in failures] or ["- none"]
    (ROOT / "eval" / "results.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
