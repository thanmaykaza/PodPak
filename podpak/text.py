"""Shared text utilities: tokenization, a light stemmer, stopwords and sentence splitting."""
from __future__ import annotations

import re

STOPWORDS = frozenset(
    """a about above after again against all am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has have having
    he her here hers herself him himself his how i if in into is it its itself just me more most my myself no
    nor not now of off on once only or other our ours ourselves out over own same she should so some such than
    that the their theirs them themselves then there these they this those through to too under until up very
    was we were what when where which while who whom why will with would you your yours yourself yourselves
    also may might must shall use used using via per""".split()
)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.\-_/][a-z0-9]+)*")
_SPLIT_RE = re.compile(r"[\-_/]")
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


def stem(word: str) -> str:
    """A deliberately small suffix stripper (keeps behaviour predictable and dependency-free)."""
    if len(word) <= 4 or word.isdigit():
        return word
    if word.endswith(("us", "ss", "is")):
        return word
    for suffix in ("ational", "ization", "fulness", "iveness", "ing", "edly", "ies", "ied", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            base = word[: -len(suffix)]
            if suffix in ("ies", "ied"):
                base += "y"
            return base
    return word


def tokenize(text: str, remove_stopwords: bool = True) -> list[str]:
    out = []
    for raw in _TOKEN_RE.findall(text.lower()):
        # compounds like "no-store" or "if-none-match" yield the joined form plus their parts
        parts = [p for p in _SPLIT_RE.split(raw) if p]
        forms = [raw.replace("-", "").replace("_", "").replace("/", "")] if len(parts) > 1 else []
        forms += parts if len(parts) > 1 else [raw]
        for t in forms:
            if remove_stopwords and t in STOPWORDS:
                continue
            out.append(stem(t))
    return out


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    return [s.strip() for s in _SENT_RE.split(text) if s.strip()]
