# Vectorless RAG vs BM25 (navigator LLM: ollama:qwen2.5-coder:3b)

| Method | Questions | Evidence hit@1 | Evidence in context | Page hit@1 | Section accuracy | Avg context words | LLM calls |
|---|---|---|---|---|---|---|---|
| vectorless-tree | 36 | 69% | 69% | 75% | 69% | 61.6 | 2.11 |
| vectorless-tree (direct) | 17 | 94% | 94% | 94% | 94% | 66.9 | 2.18 |
| vectorless-tree (paraphrased) | 19 | 47% | 47% | 58% | 47% | 56.7 | 2.05 |
| bm25-top3 | 36 | 75% | 92% | 94% | - | 348.5 | 0.0 |
| bm25-top3 (direct) | 17 | 88% | 100% | 94% | - | 355.0 | 0.0 |
| bm25-top3 (paraphrased) | 19 | 63% | 84% | 95% | - | 342.6 | 0.0 |
