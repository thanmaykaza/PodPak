from fastapi.testclient import TestClient

from podpak.api import create_app


def make_client(pipeline, settings, **overrides):
    s = settings.model_copy(update=overrides)
    return TestClient(create_app(s, pipeline))


def test_health_and_stats(pipeline, settings):
    c = make_client(pipeline, settings)
    assert c.get("/health").json()["status"] == "ok"
    r = c.get("/stats")
    assert r.json()["index"]["documents"] == 12
    assert "X-Request-ID" in r.headers


def test_query_endpoint(pipeline, settings):
    c = make_client(pipeline, settings)
    r = c.post("/query", json={"query": "What does git add do?", "mode": "hybrid_rerank"})
    assert r.status_code == 200
    body = r.json()
    assert body["citations"][0]["source"] == "git-internals.md"
    assert body["timings"]["total_ms"] >= 0


def test_query_validation(pipeline, settings):
    c = make_client(pipeline, settings, max_query_chars=20)
    assert c.post("/query", json={"query": "   "}).status_code == 422
    assert c.post("/query", json={"query": "x", "mode": "magic"}).status_code == 422
    assert c.post("/query", json={"query": "a" * 21}).status_code == 422
    assert c.post("/query", json={"query": "ok", "top_k": 99}).status_code == 422


def test_rate_limit_returns_429(pipeline, settings):
    c = make_client(pipeline, settings, rate_limit_per_minute=2)
    codes = [c.post("/query", json={"query": "What is DNS?"}).status_code for _ in range(3)]
    assert codes[:2] == [200, 200] and codes[2] == 429


def test_ingest_upload_and_query(pipeline, settings):
    c = make_client(pipeline, settings)
    doc = b"# Kafka Notes\n\nA Kafka topic is split into partitions; ordering is guaranteed only within a partition."
    r = c.post("/ingest", files={"file": ("kafka.md", doc, "text/markdown")})
    assert r.status_code == 200 and r.json()["documents"] == 13
    ans = c.post("/query", json={"query": "Where is ordering guaranteed in a Kafka topic?"}).json()
    assert ans["citations"][0]["source"] == "kafka.md"


def test_ingest_rejects_bad_files(pipeline, settings):
    c = make_client(pipeline, settings, max_upload_bytes=1000)
    assert c.post("/ingest", files={"file": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 422
    assert c.post("/ingest", files={"file": ("big.txt", b"a " * 1000, "text/plain")}).status_code == 413


def test_ui_served(pipeline, settings):
    c = make_client(pipeline, settings)
    r = c.get("/")
    assert r.status_code == 200 and "PodPak" in r.text
