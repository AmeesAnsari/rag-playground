"""Three retrievers behind one interface: keyword (BM25), dense embeddings, and hybrid (RRF)."""

from __future__ import annotations

import math
from collections import Counter
from typing import Dict, List, Protocol, Sequence, Tuple

from .chunking import Chunk, tokenize

Ranked = List[Tuple[str, float]]  # (chunk id, score), best first


class Retriever(Protocol):
    name: str

    def search(self, query: str, k: int = 5) -> Ranked: ...


class BM25Retriever:
    """Okapi BM25, written out in full so every number is explainable.

    k1 controls term-frequency saturation; b controls length normalisation.
    The defaults (1.5, 0.75) are the usual starting point.
    """

    name = "keyword (BM25)"

    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.5, b: float = 0.75):
        self.ids = [c.id for c in chunks]
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c.text)) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_len = sum(self.lengths) / max(len(self.lengths), 1)

        df: Counter = Counter()
        for doc in self.docs:
            df.update(doc.keys())
        n = len(self.docs)
        # BM25+ style idf: never negative, even for very common terms.
        self.idf: Dict[str, float] = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_terms: List[str], i: int) -> float:
        doc, length = self.docs[i], self.lengths[i]
        total = 0.0
        for term in query_terms:
            tf = doc.get(term, 0)
            if not tf:
                continue
            norm = tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * length / self.avg_len))
            total += self.idf[term] * norm
        return total

    def search(self, query: str, k: int = 5) -> Ranked:
        terms = tokenize(query)
        scored = [(self.ids[i], self.score(terms, i)) for i in range(len(self.docs))]
        scored = [s for s in scored if s[1] > 0]
        return sorted(scored, key=lambda s: s[1], reverse=True)[:k]


class DenseRetriever:
    """Cosine similarity over static embeddings from model2vec.

    model2vec distils a sentence-transformer into a small static model
    (``potion-base-8M`` is ~30 MB) that runs on CPU in milliseconds and needs
    no PyTorch, which keeps this demo light.
    """

    name = "embeddings (model2vec)"

    def __init__(self, chunks: Sequence[Chunk], model_name: str = "minishlab/potion-base-8M"):
        import numpy as np
        from model2vec import StaticModel

        self._np = np
        self.ids = [c.id for c in chunks]
        self.model = StaticModel.from_pretrained(model_name)
        self.matrix = self._normalise(self.model.encode([c.text for c in chunks]).astype("float64"))

    def _normalise(self, vectors):
        norms = self._np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / self._np.clip(norms, 1e-12, None)

    def search(self, query: str, k: int = 5) -> Ranked:
        q = self._normalise(self.model.encode([query]).astype("float64"))[0]
        # Elementwise sum instead of `@`: avoids spurious BLAS warnings in numpy 2.0 on macOS.
        sims = (self.matrix * q).sum(axis=1)
        top = self._np.argsort(-sims)[:k]
        return [(self.ids[i], float(sims[i])) for i in top]


def reciprocal_rank_fusion(rankings: Sequence[Ranked], k: int = 60) -> Ranked:
    """Merge ranked lists: each list contributes 1 / (k + rank) for every item it contains.

    RRF ignores raw scores, so BM25 scores and cosine similarities can be
    combined without any calibration. k=60 is the value from Cormack et al. (2009).
    """
    fused: Dict[str, float] = {}
    for ranking in rankings:
        for rank, (chunk_id, _) in enumerate(ranking, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return sorted(fused.items(), key=lambda s: s[1], reverse=True)


class HybridRetriever:
    name = "hybrid (BM25 + embeddings, RRF)"

    def __init__(self, *retrievers: Retriever, depth: int = 20):
        self.retrievers = retrievers
        self.depth = depth  # how deep to read each list before fusing

    def search(self, query: str, k: int = 5) -> Ranked:
        return reciprocal_rank_fusion([r.search(query, self.depth) for r in self.retrievers])[:k]
