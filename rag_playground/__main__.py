"""Command line: ``python -m rag_playground {eval,ask,chunks}``."""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

from .chunking import load_corpus
from .evaluate import evaluate, load_questions, markdown_table
from .retrievers import BM25Retriever, DenseRetriever, HybridRetriever

ROOT = Path(__file__).resolve().parent.parent


def build(corpus: Path, keyword_only: bool):
    chunks = load_corpus(corpus)
    bm25 = BM25Retriever(chunks)
    if keyword_only:
        return chunks, [bm25]
    dense = DenseRetriever(chunks)
    return chunks, [bm25, dense, HybridRetriever(bm25, dense)]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="rag_playground", description=__doc__)
    parser.add_argument("--corpus", type=Path, default=ROOT / "corpus", help="folder of .md files")
    parser.add_argument("--keyword-only", action="store_true", help="skip the embedding model (no download)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval", help="score every method on the labelled questions")
    p_eval.add_argument("--questions", type=Path, default=ROOT / "eval" / "questions.jsonl")
    p_eval.add_argument("--show-misses", action="store_true")

    p_ask = sub.add_parser("ask", help="show what each method retrieves for one question")
    p_ask.add_argument("question")
    p_ask.add_argument("-k", type=int, default=3)

    sub.add_parser("chunks", help="list the passages the corpus was split into")

    args = parser.parse_args(argv)
    chunks, retrievers = build(args.corpus, args.keyword_only)
    by_id = {c.id: c for c in chunks}

    if args.command == "chunks":
        for c in chunks:
            print(f"{c.id:<55} {len(c.text.split()):>4} words")
        print(f"\n{len(chunks)} passages from {len({c.source for c in chunks})} files")

    elif args.command == "ask":
        for r in retrievers:
            print(f"\n== {r.name}")
            for rank, (chunk_id, score) in enumerate(r.search(args.question, args.k), start=1):
                chunk = by_id[chunk_id]
                preview = textwrap.shorten(chunk.text.split("\n", 1)[-1], 110)
                print(f"{rank}. [{score:.3f}] {chunk.title}\n   {preview}")

    elif args.command == "eval":
        questions = load_questions(args.questions)
        unknown = [q.expected for q in questions if q.expected not in by_id]
        if unknown:
            raise SystemExit(f"questions.jsonl points at unknown chunk ids: {unknown}")
        reports = [evaluate(r, questions) for r in retrievers]
        print(markdown_table(reports, len(questions)))
        if args.show_misses:
            for r in reports:
                if r.misses:
                    print(f"\nMissed by {r.name}:")
                    for m in r.misses:
                        print(f"  - {m}")


if __name__ == "__main__":
    main()
