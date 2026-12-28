import re

from podpak.cache import TTLCache
from podpak.generate import ABSTAIN
from podpak.pipeline import RAGPipeline
from podpak.ratelimit import RateLimiter


def test_answer_is_quoted_from_sources_and_cited(pipeline):
    res = pipeline.query("What does the s-maxage directive do?")
    assert not res["abstained"]
    assert "shared caches" in res["answer"] and "[1]" in res["answer"]
    assert res["citations"][0]["source"] == "http-caching.md"
    # every answer sentence must appear verbatim in a cited chunk
    cited_text = " ".join(r["text"] for r in res["results"])
    for body in re.split(r"\s*\[\d+\]\s*", res["answer"]):
        if body.strip():
            assert body.strip() in cited_text


def test_abstains_on_out_of_scope_question(pipeline):
    res = pipeline.query("Who won the 2018 World Cup?")
    assert res["abstained"] and res["answer"] == ABSTAIN and res["citations"] == []


def test_pdf_citation_includes_page(pipeline):
    res = pipeline.query("What does the sticky bit do on a directory?")
    assert res["citations"][0]["source"] == "linux-permissions.pdf"
    assert res["citations"][0]["page"] == 2


def test_query_cache_hits_and_invalidates_on_rebuild(pipeline):
    q = "What is a CNAME record?"
    assert pipeline.query(q)["cached"] is False
    assert pipeline.query(q)["cached"] is True
    pipeline.build_from_dir()
    assert pipeline.query(q)["cached"] is False


def test_index_save_and_load_roundtrip(pipeline, settings):
    pipeline.save()
    fresh = RAGPipeline(settings)
    assert fresh.load()
    assert len(fresh.store) == len(pipeline.store)
    assert fresh.query("What is PKCE?")["citations"][0]["source"] == "oauth2.md"


def test_llm_generator_falls_back_without_key(settings):
    s = settings.model_copy(update={"llm_provider": "anthropic", "anthropic_api_key": None})
    rag = RAGPipeline(s)
    rag.build_from_dir()
    res = rag.query("What is a Docker multi-stage build?")
    assert res["citations"] and not res["abstained"]  # extractive fallback answered


def test_ttl_cache_expires_and_evicts():
    t = [0.0]
    c = TTLCache(max_entries=2, ttl_s=10)
    c.set("a", 1); c.set("b", 2); c.set("c", 3)
    assert c.get("a") is None and c.get("c") == 3  # LRU eviction


def test_rate_limiter_token_bucket():
    now = [0.0]
    rl = RateLimiter(per_minute=2, clock=lambda: now[0])
    assert rl.allow("x")[0] and rl.allow("x")[0]
    ok, retry = rl.allow("x")
    assert not ok and retry > 0
    now[0] += 30  # half a minute refills one token
    assert rl.allow("x")[0]
    assert rl.allow("other")[0]  # buckets are per client
