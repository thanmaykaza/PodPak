"""FastAPI service: /health, /stats, /query, /ingest, /reindex and a small web UI at /."""
from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import __version__
from .config import Settings, get_settings
from .ingest import IngestError, load_bytes
from .logging_setup import log_event, request_id_var, setup_logging
from .pipeline import RAGPipeline
from .ratelimit import RateLimiter

logger = logging.getLogger("podpak.api")
STATIC = Path(__file__).parent / "static"


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1)
    mode: str | None = Field(None, pattern="^(bm25|vector|hybrid|hybrid_rerank)$")
    top_k: int | None = Field(None, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("query must not be blank")
        return v


def create_app(settings: Settings | None = None, pipeline: RAGPipeline | None = None) -> FastAPI:
    s = settings or get_settings()
    setup_logging(s.log_level)
    app = FastAPI(title="PodPak", version=__version__)
    rag = pipeline or RAGPipeline(s)
    limiter = RateLimiter(s.rate_limit_per_minute)
    metrics = {"requests": 0, "errors": 0, "rate_limited": 0, "latency_ms_sum": 0.0}
    app.state.rag, app.state.metrics = rag, metrics

    if pipeline is None and not rag.load():
        try:
            rag.build_from_dir()
            rag.save()
        except Exception as exc:  # start anyway; /ingest can populate the index
            log_event(logger, "startup index build skipped", logging.WARNING, error=str(exc))

    @app.middleware("http")
    async def observe(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        t0 = time.perf_counter()
        try:
            if request.url.path in ("/query", "/ingest", "/reindex"):
                client = request.client.host if request.client else "unknown"
                ok, retry = limiter.allow(client)
                if not ok:
                    metrics["rate_limited"] += 1
                    return JSONResponse({"detail": "rate limit exceeded"}, status_code=429,
                                        headers={"Retry-After": str(int(retry) + 1), "X-Request-ID": rid})
            response = await call_next(request)
        except Exception:
            metrics["errors"] += 1
            logger.exception("unhandled error")
            response = JSONResponse({"detail": "internal error", "request_id": rid}, status_code=500)
        ms = (time.perf_counter() - t0) * 1000
        metrics["requests"] += 1
        metrics["latency_ms_sum"] += ms
        response.headers["X-Request-ID"] = rid
        log_event(logger, "request", method=request.method, path=request.url.path, status=response.status_code, ms=round(ms, 2))
        request_id_var.reset(token)
        return response

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "PodPak", "chunks": len(rag.store), "version": __version__}

    @app.get("/stats")
    def stats():
        m = dict(metrics)
        m["avg_latency_ms"] = round(m["latency_ms_sum"] / m["requests"], 2) if m["requests"] else 0.0
        return {"index": rag.stats(), "http": m}

    @app.post("/query")
    def query(req: QueryRequest):
        if len(req.query) > s.max_query_chars:
            raise HTTPException(422, f"query longer than {s.max_query_chars} characters")
        if len(rag.store) == 0:
            raise HTTPException(503, "index is empty; ingest documents first")
        return rag.query(req.query, req.mode, req.top_k)

    @app.post("/ingest")
    async def ingest(file: UploadFile = File(...)):
        name = Path(file.filename or "").name  # strip any client-supplied directories
        data = await file.read(s.max_upload_bytes + 1)
        if len(data) > s.max_upload_bytes:
            raise HTTPException(413, f"file larger than {s.max_upload_bytes} bytes")
        try:
            doc = load_bytes(data, name)
        except IngestError as exc:
            raise HTTPException(422, str(exc)) from exc
        stats = rag.add_document(doc)
        rag.save()
        return {"ingested": name, **stats}

    @app.post("/reindex")
    def reindex():
        stats = rag.build_from_dir()
        rag.save()
        return stats

    @app.get("/")
    def ui():
        return FileResponse(STATIC / "index.html")

    return app


app = None  # created lazily by `uvicorn podpak.api:get_app --factory`


def get_app() -> FastAPI:
    return create_app()
