"""Command line: `python -m podpak.cli build|query|serve`."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import get_settings
from .logging_setup import setup_logging
from .pipeline import RAGPipeline


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="podpak")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="ingest a directory and persist the index")
    b.add_argument("--data", type=Path, default=None)
    q = sub.add_parser("query", help="ask a question against the persisted index")
    q.add_argument("question")
    q.add_argument("--mode", default=None, choices=["bm25", "vector", "hybrid", "hybrid_rerank"])
    q.add_argument("--json", action="store_true")
    sv = sub.add_parser("serve", help="run the HTTP API")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    a = p.parse_args(argv)

    s = get_settings()
    setup_logging("WARNING" if a.cmd == "query" else s.log_level)
    if a.cmd == "serve":
        import uvicorn

        uvicorn.run("podpak.api:get_app", factory=True, host=a.host, port=a.port)
        return 0
    rag = RAGPipeline(s)
    if a.cmd == "build":
        stats = rag.build_from_dir(a.data)
        rag.save()
        print(json.dumps(stats))
        return 0
    if not rag.load():
        rag.build_from_dir()
        rag.save()
    res = rag.query(a.question, a.mode)
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print(res["answer"])
    for c in res["citations"]:
        page = f", p.{c['page']}" if c["page"] else ""
        print(f"  [{c['n']}] {c['source']}{page} — {c['heading']}")
    print(f"({res['timings']['total_ms']} ms, mode={res['mode']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
