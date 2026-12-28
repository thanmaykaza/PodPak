import pytest

from podpak.ingest import IngestError, load_bytes, load_directory


def test_markdown_title_from_heading():
    doc = load_bytes(b"# My Title\n\nBody text.", "a.md")
    assert doc.title == "My Title" and "Body text." in doc.text


def test_rejects_unsupported_type():
    with pytest.raises(IngestError):
        load_bytes(b"x", "image.png")


def test_rejects_empty_text():
    with pytest.raises(IngestError):
        load_bytes(b"   \n  ", "empty.txt")


def test_rejects_corrupt_pdf():
    with pytest.raises(IngestError):
        load_bytes(b"%PDF-1.4 not really a pdf", "bad.pdf")


def test_loads_sample_corpus_all_formats(settings):
    docs = load_directory(settings.data_dir)
    suffixes = {d.source.rsplit(".", 1)[1] for d in docs}
    assert len(docs) == 12 and {"md", "txt", "pdf"} <= suffixes
    pdf = next(d for d in docs if d.source.endswith(".pdf"))
    assert len(pdf.pages) == 2
