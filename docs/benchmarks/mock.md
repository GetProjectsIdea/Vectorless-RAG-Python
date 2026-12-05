# Vectorless RAG vs BM25 (navigator LLM: mock)

| Method | Questions | Evidence hit@1 | Evidence in context | Page hit@1 | Section accuracy | Avg context words | LLM calls |
|---|---|---|---|---|---|---|---|
| vectorless-tree | 36 | 64% | 69% | 72% | 58% | 70.6 | 2.06 |
| vectorless-tree (direct) | 17 | 88% | 88% | 88% | 88% | 52.2 | 1.88 |
| vectorless-tree (paraphrased) | 19 | 42% | 53% | 58% | 32% | 87.0 | 2.21 |
| bm25-top3 | 36 | 75% | 92% | 94% | - | 348.5 | 0.0 |
| bm25-top3 (direct) | 17 | 88% | 100% | 94% | - | 355.0 | 0.0 |
| bm25-top3 (paraphrased) | 19 | 63% | 84% | 95% | - | 342.6 | 0.0 |
