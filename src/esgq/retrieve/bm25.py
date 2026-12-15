"""Okapi BM25 over in-memory chunks. Evidence packs are small enough to score fully."""

import math

from esgq.models import Chunk
from esgq.retrieve.tokenize import tokenize


class BM25Index:
    """An in-memory BM25 index. It is rebuilt for each run."""

    def __init__(self, chunks: list[Chunk], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._doc_tokens = [tokenize(chunk.text) for chunk in chunks]
        self._df: dict[str, int] = {}
        for tokens in self._doc_tokens:
            for term in set(tokens):
                self._df[term] = self._df.get(term, 0) + 1
        if self._doc_tokens:
            self._avgdl = sum(len(tokens) for tokens in self._doc_tokens) / len(self._doc_tokens)
        else:
            self._avgdl = 0.0

    def scores(self, query: str) -> list[tuple[Chunk, float]]:
        if not self.chunks or self._avgdl == 0:
            return [(chunk, 0.0) for chunk in self.chunks]
        query_tokens = tokenize(query)
        total = len(self.chunks)
        scored: list[tuple[Chunk, float]] = []
        for chunk, tokens in zip(self.chunks, self._doc_tokens, strict=True):
            scored.append((chunk, self._score(query_tokens, tokens, total)))
        return scored

    def _score(self, query_tokens: list[str], doc_tokens: list[str], total: int) -> float:
        if not doc_tokens:
            return 0.0
        frequencies: dict[str, int] = {}
        for token in doc_tokens:
            frequencies[token] = frequencies.get(token, 0) + 1
        length = len(doc_tokens)
        score = 0.0
        for term in set(query_tokens):
            freq = frequencies.get(term, 0)
            if freq == 0:
                continue
            document_frequency = self._df.get(term, 0)
            idf = math.log(1 + (total - document_frequency + 0.5) / (document_frequency + 0.5))
            denominator = freq + self.k1 * (1 - self.b + self.b * length / self._avgdl)
            score += idf * (freq * (self.k1 + 1)) / denominator
        return score
