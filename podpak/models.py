"""Core data types."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Document:
    doc_id: str
    source: str  # file name relative to the data dir
    text: str
    pages: list[tuple[int, str]] = field(default_factory=list)  # (page_number, text) for PDFs
    title: str = ""


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    source: str
    text: str
    page: int | None = None
    heading: str = ""
    position: int = 0  # order of the chunk within its document

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float
    scores: dict = field(default_factory=dict)  # per-stage scores for debugging/observability
