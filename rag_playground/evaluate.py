"""Retrieval metrics: hit@k and mean reciprocal rank (MRR)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

from .retrievers import Retriever


@dataclass
class Question:
    question: str
    expected: str  # chunk id that should be retrieved


@dataclass
class Report:
    name: str
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    mrr: float
    misses: List[str]  # questions whose expected chunk wasn't in the top 5


def load_questions(path: Path) -> List[Question]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(Question(**json.loads(line)))
    return rows


def evaluate(retriever: Retriever, questions: Sequence[Question], depth: int = 5) -> Report:
    hits = {1: 0, 3: 0, 5: 0}
    reciprocal_sum = 0.0
    misses = []
    for q in questions:
        ranked_ids = [chunk_id for chunk_id, _ in retriever.search(q.question, depth)]
        rank = ranked_ids.index(q.expected) + 1 if q.expected in ranked_ids else None
        if rank is None:
            misses.append(q.question)
            continue
        reciprocal_sum += 1.0 / rank
        for k in hits:
            if rank <= k:
                hits[k] += 1
    n = max(len(questions), 1)
    return Report(retriever.name, hits[1] / n, hits[3] / n, hits[5] / n, reciprocal_sum / n, misses)


def markdown_table(reports: Sequence[Report], n_questions: int) -> str:
    lines = [
        f"| Method ({n_questions} questions) | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "|---|---|---|---|---|",
    ]
    for r in reports:
        lines.append(f"| {r.name} | {r.hit_at_1:.0%} | {r.hit_at_3:.0%} | {r.hit_at_5:.0%} | {r.mrr:.3f} |")
    return "\n".join(lines)
