"""Classic chunk + BM25 baseline (Okapi BM25, no embeddings either, but no structure)."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .text import strip_markdown, tokenize
from .tree import DocumentTree


@dataclass
class Chunk:
    chunk_id: int
    text: str
    start_page: int
    end_page: int

    @property
    def pages(self) -> str:
        return f"p. {self.start_page}" if self.start_page == self.end_page else f"pp. {self.start_page}-{self.end_page}"


def chunk_pages(tree: DocumentTree, chunk_words: int = 120, overlap: int = 30) -> list[Chunk]:
    """Fixed-size word windows over the whole document, ignoring headings (the usual RAG recipe)."""
    if chunk_words <= 0 or not 0 <= overlap < chunk_words:
        raise ValueError("need chunk_words > 0 and 0 <= overlap < chunk_words")
    stream: list[tuple[str, int]] = []
    for page in tree.pages:
        stream.extend((w, page.number) for w in strip_markdown(page.text).split())
    chunks: list[Chunk] = []
    step = chunk_words - overlap
    for i, start in enumerate(range(0, max(len(stream) - overlap, 1), step)):
        window = stream[start : start + chunk_words]
        if not window:
            break
        chunks.append(Chunk(i, " ".join(w for w, _ in window), window[0][1], window[-1][1]))
    return chunks


class BM25:
    """Okapi BM25 over pre-tokenised documents."""

    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.tf = [Counter(d) for d in docs]
        self.lengths = [len(d) for d in docs]
        self.avgdl = (sum(self.lengths) / len(docs)) if docs else 0.0
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: list[str], index: int) -> float:
        tf, dl = self.tf[index], self.lengths[index]
        s = 0.0
        for t in query:
            f = tf.get(t, 0)
            if not f:
                continue
            denom = f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
            s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
        return s

    def top(self, query: list[str], k: int = 3) -> list[tuple[int, float]]:
        scores = [(i, self.score(query, i)) for i in range(len(self.docs))]
        scores.sort(key=lambda x: (-x[1], x[0]))
        return scores[:k]


class BM25Retriever:
    def __init__(self, tree: DocumentTree, chunk_words: int = 120, overlap: int = 30):
        self.tree = tree
        self.chunks = chunk_pages(tree, chunk_words, overlap)
        self.index = BM25([tokenize(c.text) for c in self.chunks])

    def retrieve(self, question: str, k: int = 3) -> list[tuple[Chunk, float]]:
        return [(self.chunks[i], s) for i, s in self.index.top(tokenize(question), k)]
