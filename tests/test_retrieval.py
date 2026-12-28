import numpy as np

from podpak.bm25 import BM25Index
from podpak.embeddings import LocalLSAEmbedder
from podpak.models import Chunk
from podpak.retrieval import reciprocal_rank_fusion
from podpak.vectorstore import NumpyVectorStore


def test_bm25_ranks_exact_term_match_first():
    idx = BM25Index()
    idx.build(["the cat sat", "dogs bark loudly", "a cat and a dog"])
    assert idx.search("dogs bark", 3)[0][0] == 1


def test_rrf_rewards_agreement():
    fused = reciprocal_rank_fusion([[1, 2, 3], [3, 1, 4]], k=60)
    assert fused[0][0] == 1  # ranked high by both lists
    assert {i for i, _ in fused} == {1, 2, 3, 4}


def test_vector_store_cosine_search_and_persistence(tmp_path):
    store = NumpyVectorStore()
    chunks = [Chunk(f"c{i}", "d", "s", f"text {i}") for i in range(3)]
    vecs = np.eye(3, dtype=np.float32)
    store.add(chunks, vecs)
    assert store.search(np.array([0, 1, 0], dtype=np.float32), 1)[0][0] == 1
    store.save(tmp_path)
    loaded = NumpyVectorStore.load(tmp_path)
    assert len(loaded) == 3 and loaded.chunks[2].chunk_id == "c2"


def test_local_embedder_relates_similar_texts(tmp_path):
    texts = ["git branch commit merge", "git rebase commit history", "dns resolver record ttl", "dns name server zone"]
    emb = LocalLSAEmbedder(dim=8)
    emb.fit(texts)
    v = emb.embed(["commit history in git", "dns record"])
    sims = v @ emb.embed(texts).T
    assert sims[0, :2].min() > sims[0, 2:].max()
    assert sims[1, 2:].min() > sims[1, :2].max()
    emb.save(tmp_path)
    again = LocalLSAEmbedder.load(tmp_path)
    assert np.allclose(again.embed(["dns record"]), v[1:2], atol=1e-5)


def test_hybrid_rerank_finds_right_document(pipeline):
    hits = pipeline.retrieve("Which PostgreSQL index type is used for JSONB containment?", "hybrid_rerank", 3)
    assert hits[0].chunk.source == "postgres-indexes.md"
    assert "rerank_features" in hits[0].scores


def test_all_modes_return_results(pipeline):
    for mode in ("bm25", "vector", "hybrid", "hybrid_rerank"):
        assert pipeline.retrieve("TCP three-way handshake", mode, 3)
