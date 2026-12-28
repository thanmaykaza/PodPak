"""Structure-aware chunking with overlap.

Documents are split on markdown headings / blank lines first, then packed into chunks of
about `chunk_size` tokens. Paragraphs longer than a chunk are split on sentence boundaries.
Consecutive chunks share `overlap` tokens so facts near a boundary appear whole in one chunk.
PDF chunks keep their page number for citations.
"""
from __future__ import annotations

import re

from .models import Chunk, Document
from .text import split_sentences

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def _n_tokens(text: str) -> int:
    return len(text.split())


def _blocks(text: str) -> list[tuple[str, str]]:
    """Return (heading, paragraph) pairs, tracking the most recent markdown heading."""
    heading = ""
    out: list[tuple[str, str]] = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        lines = para.split("\n")
        m = _HEADING_RE.match(lines[0])
        if m:
            heading = m.group(2).strip()
            rest = "\n".join(lines[1:]).strip()
            if rest:
                out.append((heading, rest))
            continue
        out.append((heading, " ".join(l.strip() for l in lines)))
    return out


def _units(paragraph: str, chunk_size: int) -> list[str]:
    if _n_tokens(paragraph) <= chunk_size:
        return [paragraph]
    units: list[str] = []
    for sent in split_sentences(paragraph):
        words = sent.split()
        while len(words) > chunk_size:  # pathological sentence: hard split
            units.append(" ".join(words[:chunk_size]))
            words = words[chunk_size:]
        if words:
            units.append(" ".join(words))
    return units


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[tuple[str, str]]:
    """Return (heading, chunk_text) tuples."""
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")
    chunks: list[tuple[str, str]] = []
    cur: list[str] = []
    cur_heading = ""

    def flush() -> None:
        if cur:
            chunks.append((cur_heading, " ".join(cur)))

    for heading, para in _blocks(text):
        for unit in _units(para, chunk_size):
            if cur and (_n_tokens(" ".join(cur)) + _n_tokens(unit) > chunk_size or heading != cur_heading):
                flush()
                tail = " ".join(cur).split()[-overlap:] if overlap and heading == cur_heading else []
                cur = [" ".join(tail)] if tail else []
            if not cur:
                cur_heading = heading
            cur.append(unit)
    flush()
    return chunks


def chunk_document(doc: Document, chunk_size: int, overlap: int) -> list[Chunk]:
    parts: list[tuple[int | None, str, str]] = []
    if doc.pages:
        for page, text in doc.pages:
            parts.extend((page, h, t) for h, t in chunk_text(text, chunk_size, overlap))
    else:
        parts.extend((None, h, t) for h, t in chunk_text(doc.text, chunk_size, overlap))
    return [
        Chunk(
            chunk_id=f"{doc.doc_id}:{i}",
            doc_id=doc.doc_id,
            source=doc.source,
            text=t,
            page=page,
            heading=h or doc.title,
            position=i,
        )
        for i, (page, h, t) in enumerate(parts)
    ]
