"""Document loading for .pdf, .txt and .md files, with validation."""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

from .models import Document

logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md", ".markdown"}


class IngestError(ValueError):
    """Raised for unsupported, empty or unreadable documents."""


def _doc_id(source: str, text: str) -> str:
    return hashlib.sha1(f"{source}\n{text}".encode("utf-8")).hexdigest()[:12]


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def load_pdf_bytes(data: bytes, source: str) -> Document:
    try:
        from pypdf import PdfReader
        import io
    except ImportError as exc:  # pragma: no cover
        raise IngestError("pypdf is required for PDF ingestion") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(i + 1, _clean(p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    except Exception as exc:  # pypdf raises many types on malformed input
        raise IngestError(f"could not parse PDF {source}: {exc}") from exc
    pages = [(n, t) for n, t in pages if t]
    if not pages:
        raise IngestError(f"no extractable text in {source} (scanned PDFs need OCR)")
    text = "\n\n".join(t for _, t in pages)
    return Document(doc_id=_doc_id(source, text), source=source, text=text, pages=pages, title=Path(source).stem)


def load_text_bytes(data: bytes, source: str) -> Document:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    text = _clean(text)
    if not text:
        raise IngestError(f"{source} is empty")
    title = Path(source).stem
    m = re.search(r"^#\s+(.+)$", text, flags=re.M)
    if m:
        title = m.group(1).strip()
    return Document(doc_id=_doc_id(source, text), source=source, text=text, title=title)


def load_bytes(data: bytes, source: str) -> Document:
    suffix = Path(source).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise IngestError(f"unsupported file type {suffix!r}; supported: {sorted(SUPPORTED_SUFFIXES)}")
    if suffix == ".pdf":
        return load_pdf_bytes(data, source)
    return load_text_bytes(data, source)


def load_directory(path: Path) -> list[Document]:
    if not path.is_dir():
        raise IngestError(f"{path} is not a directory")
    docs: list[Document] = []
    for file in sorted(path.rglob("*")):
        if not file.is_file() or file.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        try:
            docs.append(load_bytes(file.read_bytes(), str(file.relative_to(path))))
        except IngestError as exc:
            logger.warning("skipping document", extra={"extra_fields": {"file": str(file), "error": str(exc)}})
    return docs
