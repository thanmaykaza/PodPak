import pytest

from podpak.chunking import chunk_document, chunk_text
from podpak.models import Document
from podpak.text import split_sentences, stem, tokenize


def test_tokenize_removes_stopwords_and_stems():
    # "caches" and "caching" share a stem, so either form matches the other
    assert tokenize("The caches are caching responses") == ["cach", "cach", "respons"]


def test_tokenize_keeps_compound_and_parts():
    toks = tokenize("no-store and If-None-Match")
    assert "nostore" in toks and "store" in toks and "ifnonematch" in toks and "match" in toks


def test_stem_leaves_short_and_us_words():
    assert stem("status") == "status" and stem("dns") == "dns"


def test_split_sentences():
    assert split_sentences("One here. Two there! Three?") == ["One here.", "Two there!", "Three?"]


def test_chunks_respect_size_and_overlap():
    text = " ".join(f"word{i}." for i in range(500))
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) > 4
    sizes = [len(c[1].split()) for c in chunks]
    assert max(sizes) <= 100 + 20
    first, second = chunks[0][1].split(), chunks[1][1].split()
    assert first[-20:] == second[:20]  # overlap carried into the next chunk


def test_chunks_track_markdown_headings():
    text = "# Title\n\nIntro text here.\n\n## Part A\n\nAlpha content.\n\n## Part B\n\nBeta content."
    heads = [h for h, _ in chunk_text(text, 50, 10)]
    assert heads == ["Title", "Part A", "Part B"]


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        chunk_text("a b c", chunk_size=10, overlap=10)


def test_pdf_chunks_keep_page_numbers():
    doc = Document("d1", "x.pdf", "p1 text\n\np2 text", pages=[(1, "First page text."), (2, "Second page text.")])
    chunks = chunk_document(doc, 50, 10)
    assert [c.page for c in chunks] == [1, 2]
