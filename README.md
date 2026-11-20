# rag-playground

[![CI](https://github.com/AmeesAnsari/rag-playground/actions/workflows/ci.yml/badge.svg)](https://github.com/AmeesAnsari/rag-playground/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A small, readable benchmark of three ways to find the right passage before an LLM answers: **keyword search (BM25)**, **embeddings**, and **hybrid (both, merged with reciprocal rank fusion)**.

Retrieval quality caps answer quality, since the model can't use a passage it was never shown. This repo measures retrieval on its own, with no LLM in the loop, so the numbers reflect the search alone.

The corpus is my [AI Agents Handbook](https://github.com/AmeesAnsari/ai-agents-handbook): 9 chapters split into 59 passages, with 30 labelled questions.

## Results

| Method (30 questions) | Hit@1 | Hit@3 | Hit@5 | MRR |
|---|---|---|---|---|
| keyword (BM25) | 63% | 83% | 93% | 0.751 |
| embeddings (model2vec) | 57% | 73% | 83% | 0.668 |
| hybrid (BM25 + embeddings, RRF) | 63% | 83% | 87% | 0.736 |

*Hit@k: the expected passage was in the top k. MRR: mean of 1 / rank of the expected passage (higher is better).*

### What this shows

- **Keyword search wins on this corpus.** The handbook is technical and the questions share its vocabulary ("Mcp-Session-Id", "hit@k", "lethal trifecta"), which is exactly where BM25 is strong.
- **The small static embedding model trails.** `potion-base-8M` is ~30 MB and runs on a laptop CPU in milliseconds, but it can't match a full transformer embedding model on paraphrases.
- **Hybrid doesn't help here, and that's a real finding.** RRF gives both lists equal weight, so a weaker list can push a correct BM25 hit down. Hybrid pays off when the two methods fail on *different* questions. Here the embedding model also misses both questions BM25 misses, so it has nothing to add, and its wrong answers pull two of BM25's correct hits out of the top 5.
- **Benchmark your own data before picking a method.** Hybrid is often the right default for messy ops data, but this repo shows why to measure rather than assume.

Run `python -m rag_playground eval --show-misses` to see exactly which questions each method gets wrong.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m rag_playground eval --show-misses        # the table above
python -m rag_playground ask "agent keeps calling the same failing tool"
python -m rag_playground chunks                    # how the corpus was split
```

The first run downloads the ~30 MB embedding model from Hugging Face. Add `--keyword-only` to skip it entirely; BM25 has no dependencies outside the standard library.

## How it works

| File | What it does |
|---|---|
| [`chunking.py`](rag_playground/chunking.py) | Splits markdown at `##` headings so each passage covers one idea, with stable IDs like `03-mcp#security-notes`. |
| [`retrievers.py`](rag_playground/retrievers.py) | BM25 written out in full (no library), cosine search over [model2vec](https://github.com/MinishLab/model2vec) embeddings, and reciprocal rank fusion. |
| [`evaluate.py`](rag_playground/evaluate.py) | Hit@1/3/5 and MRR over [`eval/questions.jsonl`](eval/questions.jsonl). |

**Try your own documents:** point `--corpus` at any folder of `.md` files and write a `questions.jsonl` with `{"question": ..., "expected": "<chunk id>"}` per line. `python -m rag_playground --corpus my_docs chunks` lists the IDs.

## Ideas to extend

- Swap in a full transformer embedding model and see whether hybrid overtakes BM25.
- Add a cross-encoder re-ranker on the top 20 results.
- Try weighted RRF, giving BM25 more weight on technical corpora.

## Tests

```bash
python -m unittest -v
```

The tests cover chunking, BM25 and fusion and don't download the model. CI runs them plus the full evaluation on every push.

## References

- Robertson & Zaragoza, [The Probabilistic Relevance Framework: BM25 and Beyond](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf).
- Cormack, Clarke & Büttcher, [Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf) (2009).
- MinishLab, [model2vec](https://github.com/MinishLab/model2vec).

## License

Code is MIT. The corpus is from the AI Agents Handbook (CC BY 4.0).
