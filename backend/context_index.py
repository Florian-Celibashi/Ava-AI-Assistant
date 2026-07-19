from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Iterable, List


TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9+#\-.]*")
TOKEN_PART_PATTERN = re.compile(r"[+#.\-]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "at",
    "can",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "the",
    "to",
    "what",
    "when",
    "where",
    "will",
    "with",
    "florian",
}


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _tokenize(value: str) -> List[str]:
    tokens: List[str] = []
    for match in TOKEN_PATTERN.findall(value.lower()):
        variants = [match]
        variants.extend(part for part in TOKEN_PART_PATTERN.split(match) if part)
        for variant in variants:
            if variant in STOPWORDS:
                continue
            tokens.append(variant)
            if (
                len(variant) > 4
                and variant.endswith("s")
                and not variant.endswith(("ss", "us", "is"))
            ):
                tokens.append(variant[:-1])
            if len(variant) > 5 and variant.endswith("ing"):
                stem = variant[:-3]
                if len(stem) > 3 and len(stem) >= 2 and stem[-1] == stem[-2]:
                    stem = stem[:-1]
                tokens.append(stem)
            if len(variant) > 4 and variant.endswith("ed"):
                tokens.append(variant[:-2])
    return tokens


def _flatten_context(data: Any, prefix: str = "") -> Iterable[str]:
    if isinstance(data, dict):
        for key, value in data.items():
            nested_prefix = f"{prefix}.{key}" if prefix else str(key)
            yield from _flatten_context(value, nested_prefix)
        return
    if isinstance(data, list):
        for idx, value in enumerate(data):
            nested_prefix = f"{prefix}[{idx}]"
            yield from _flatten_context(value, nested_prefix)
        return
    if data is None:
        return
    scalar = str(data).strip()
    if not scalar:
        return
    yield _normalize_text(f"{prefix}: {scalar}" if prefix else scalar)


def _build_chunks(lines: List[str], *, target_chars: int = 650, overlap_lines: int = 1) -> List[str]:
    if not lines:
        return []

    chunks: List[str] = []
    current: List[str] = []

    for line in lines:
        candidate = current + [line]
        if current and len("\n".join(candidate)) > target_chars:
            chunks.append("\n".join(current))
            current = current[-overlap_lines:] if overlap_lines else []
        current.append(line)

    if current:
        chunks.append("\n".join(current))

    return chunks


def _build_semantic_chunks(data: Any, *, target_chars: int = 900) -> List[str]:
    """Keep related records together instead of splitting on arbitrary character boundaries."""
    if not isinstance(data, dict):
        return _build_chunks(list(_flatten_context(data)), target_chars=target_chars)

    root_lines: List[str] = []
    chunks: List[str] = []

    for key, value in data.items():
        if isinstance(value, list) and value and any(
            isinstance(item, (dict, list)) for item in value
        ):
            for idx, item in enumerate(value):
                item_lines = list(_flatten_context(item, f"{key}[{idx}]"))
                chunks.extend(
                    _build_chunks(item_lines, target_chars=target_chars, overlap_lines=2)
                )
            continue

        if isinstance(value, (dict, list)):
            section_lines = list(_flatten_context(value, key))
            chunks.extend(
                _build_chunks(section_lines, target_chars=target_chars, overlap_lines=2)
            )
            continue

        root_lines.extend(_flatten_context(value, key))

    if root_lines:
        chunks.insert(0, "\n".join(root_lines))

    return chunks


@dataclass(frozen=True)
class SearchHit:
    text: str
    score: float


class ContextIndex:
    def __init__(self, chunks: List[str]):
        self.chunks = chunks
        self._doc_terms = [Counter(_tokenize(chunk)) for chunk in chunks]
        self._doc_lengths = [sum(counter.values()) for counter in self._doc_terms]
        self._avg_doc_length = (
            sum(self._doc_lengths) / len(self._doc_lengths)
            if self._doc_lengths
            else 1.0
        )
        self._idf = self._compute_idf()

    def _compute_idf(self) -> dict[str, float]:
        doc_count = max(len(self._doc_terms), 1)
        term_document_frequency: Counter[str] = Counter()

        for terms in self._doc_terms:
            for term in terms:
                term_document_frequency[term] += 1

        idf: dict[str, float] = {}
        for term, df in term_document_frequency.items():
            idf[term] = math.log1p((doc_count - df + 0.5) / (df + 0.5))

        return idf

    def search(self, query: str, *, top_k: int = 4) -> List[SearchHit]:
        query = _normalize_text(query)
        if not query or not self.chunks:
            return []

        terms = _tokenize(query)
        if not terms:
            return []

        scores: List[tuple[int, float]] = []
        k1 = 1.4
        b = 0.75
        query_lower = query.lower()

        for idx, doc_terms in enumerate(self._doc_terms):
            doc_len = self._doc_lengths[idx] or 1
            score = 0.0

            for term in terms:
                term_frequency = doc_terms.get(term, 0)
                if term_frequency == 0:
                    continue

                idf = self._idf.get(term, 0.0)
                denominator = term_frequency + k1 * (1 - b + b * (doc_len / self._avg_doc_length))
                score += idf * ((term_frequency * (k1 + 1)) / denominator)

            if query_lower in self.chunks[idx].lower():
                score += 0.8

            if score > 0:
                scores.append((idx, score))

        scores.sort(key=lambda item: item[1], reverse=True)
        top_scores = scores[:top_k]
        return [SearchHit(text=self.chunks[idx], score=score) for idx, score in top_scores]

    def fallback(self, *, top_k: int = 4) -> List[SearchHit]:
        if not self.chunks or top_k <= 0:
            return []
        # Keep deterministic and pull early profile chunks in source order.
        selected = self.chunks[:top_k]
        return [SearchHit(text=chunk, score=0.01) for chunk in selected]


def build_context_index(context_path: Path) -> ContextIndex:
    with context_path.open("r", encoding="utf-8") as handle:
        context_obj = json.load(handle)

    chunks = _build_semantic_chunks(context_obj)
    return ContextIndex(chunks)
