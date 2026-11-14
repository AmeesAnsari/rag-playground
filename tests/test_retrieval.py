"""Fast tests: no model download needed (the dense retriever is not exercised here)."""

import unittest

from rag_playground.chunking import chunk_markdown, slugify, tokenize
from rag_playground.evaluate import Question, evaluate
from rag_playground.retrievers import BM25Retriever, reciprocal_rank_fusion

DOC = """# Title

Intro text.

## Error codes
The service returns E1234 when the meter is offline.

## Paraphrase
Outages happen when the service goes down.
"""


class ChunkingTests(unittest.TestCase):
    def test_splits_on_level_two_headings(self):
        chunks = chunk_markdown("doc.md", DOC)
        self.assertEqual([c.id for c in chunks], ["doc#intro", "doc#error-codes", "doc#paraphrase"])
        self.assertEqual(chunks[1].title, "Title › Error codes")

    def test_slugify(self):
        self.assertEqual(slugify("What changed in the 2026-07-28 spec"), "what-changed-in-the-2026-07-28-spec")

    def test_tokenize_keeps_ids_together(self):
        self.assertIn("mcp-session-id", tokenize("the Mcp-Session-Id header"))
        self.assertIn("hit@k", tokenize("What does hit@k measure?"))


class BM25Tests(unittest.TestCase):
    def setUp(self):
        self.chunks = chunk_markdown("doc.md", DOC)
        self.bm25 = BM25Retriever(self.chunks)

    def test_exact_term_ranks_first(self):
        self.assertEqual(self.bm25.search("E1234")[0][0], "doc#error-codes")

    def test_no_match_returns_nothing(self):
        self.assertEqual(self.bm25.search("kubernetes"), [])

    def test_evaluate_counts_hits(self):
        report = evaluate(self.bm25, [Question("E1234 offline", "doc#error-codes"), Question("zzz", "doc#intro")])
        self.assertEqual(report.hit_at_1, 0.5)
        self.assertEqual(report.misses, ["zzz"])


class FusionTests(unittest.TestCase):
    def test_item_in_both_lists_wins(self):
        fused = reciprocal_rank_fusion([[("a", 9.0), ("b", 5.0)], [("b", 0.9), ("c", 0.8)]])
        self.assertEqual(fused[0][0], "b")

    def test_scores_are_scale_free(self):
        same = reciprocal_rank_fusion([[("a", 1000.0), ("b", 1.0)]])
        also = reciprocal_rank_fusion([[("a", 0.2), ("b", 0.1)]])
        self.assertEqual(same, also)


if __name__ == "__main__":
    unittest.main()
