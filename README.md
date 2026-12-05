# Vectorless RAG in Python (PageIndex-Style Tree Retrieval, No Embeddings)

[![CI](https://github.com/GetProjectsIdea/Vectorless-RAG-Python/actions/workflows/ci.yml/badge.svg)](https://github.com/GetProjectsIdea/Vectorless-RAG-Python/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Vectorless RAG** answers questions from long documents without chunking, embeddings or a vector database.
Instead, it builds a **section tree** (a table of contents with a title, page range and summary for every
section) and lets an **LLM navigate the tree** the way you use the contents page of a textbook:
open the right chapter, then the right section, then answer from that text with a citation.

This repo is a complete, small and fully tested implementation of the idea popularised by
[PageIndex](https://github.com/VectifyAI/PageIndex), built for students:

- **Tree builder** for Markdown and PDF notes (headings, PDF bookmarks or numbered headings like `2.3 Round Robin`)
- **Pluggable LLM navigator**: a local model through [Ollama](https://ollama.com) or a deterministic **mock** for offline tests
- **Answers with citations** (`[3.2] 3.2 Banker's Algorithm (p. 4)`) and a visible reasoning path
- **BM25 baseline** over classic fixed-size chunks, plus an **eval script** on a 36-question student-notes dataset
- Zero required dependencies (standard library only); `pypdf` is optional for PDFs
- 119 pytest tests that run **offline** (no Ollama, no API key), CI on Python 3.10 to 3.13

Full tutorial: **https://getprojects.org/vectorless-rag-python/**

## How it works

```
notes.md / notes.pdf
        |
        v
  parse_path()  ->  DocumentTree           (title, page range, summary per section)
                         |
   question -->  TreeNavigator  --prompt-->  LLM (Ollama or MockLLM)
                         |   <--{"selected": ["3"]}--
                         |   ... descends level by level ...
                         v
               leaf section text  --prompt-->  LLM  -->  answer + citations
```

1. **Index:** headings become nodes. Each node stores its own text, its page range (rolled up from its
   children) and a short extractive summary with keywords from its whole subtree.
2. **Navigate:** at each level the navigator shows the LLM only the child titles, page ranges and summaries,
   and asks for JSON like `{"selected": ["2"], "reason": "..."}`. It follows up to 2 branches, with a
   budget on LLM calls.
3. **Answer:** only the chosen section text (usually 40 to 120 words here) is sent to the LLM, which answers and
   cites the section ids. Nothing is embedded and nothing is stored in a vector database.

## Quick start

```bash
git clone https://github.com/GetProjectsIdea/Vectorless-RAG-Python.git
cd Vectorless-RAG-Python
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"                                 # or: pip install -e ".[pdf]"
pytest                                                  # 119 passed
```

### Look at the tree

```bash
vrag tree data/notes/operating-systems.md
```

```
Operating Systems: Unit Notes (pp. 1-7)
[1] 1 Processes and Threads (p. 1)
  [1.1] 1.1 Process States (p. 1)
  [1.2] 1.2 Threads (p. 1)
[2] 2 CPU Scheduling (pp. 2-3)
  [2.1] 2.1 FCFS and SJF (p. 2)
  [2.2] 2.2 Round Robin (p. 3)
  [2.3] 2.3 Priority Scheduling (p. 3)
[3] 3 Deadlocks (pp. 4-5)
  ...
```

Save it as JSON (the "index" of vectorless RAG): `vrag index data/notes/operating-systems.md -o os.tree.json`

### Ask a question

Offline, with the deterministic mock navigator:

```bash
vrag ask data/notes/operating-systems.md "How do we stop low-importance jobs from never getting the processor?"
```

With a real local model through Ollama:

```bash
ollama pull qwen2.5-coder:3b         # any small instruct model works, e.g. llama3.2:3b, qwen2.5:3b
vrag ask data/notes/operating-systems.md "How do we stop low-importance jobs from never getting the processor?" \
  --llm ollama --model qwen2.5-coder:3b
```

```
Q: How do we stop low-importance jobs from never getting the processor?
  Contents -> 2  (The question asks about stopping low-importance jobs from never getting the processor, which is related to CPU scheduling.)
  2 CPU Scheduling -> 2.3  (Priority Scheduling is the most likely section to contain the answer ...)
A: To stop low-importance jobs from never getting the processor, aging is used. This involves gradually increasing
   the priority of a process as it waits in the ready queue, which helps prevent starvation.
   source: [2.3] 2.3 Priority Scheduling (p. 3)
   llm calls: 3, context words: 46
```

Add `--json` to get the answer, citations and navigation path as JSON. Set `OLLAMA_HOST` if Ollama runs on another machine.

### Use your own notes

- **Markdown:** use `#`, `##`, `###` headings. Mark pages with `<!-- page 5 -->` (or form feeds); otherwise a
  page is counted every ~350 words.
- **PDF:** `pip install -e ".[pdf]"`. Bookmarks (the PDF outline) are used when present; otherwise numbered
  headings such as `3 Deadlocks` and `3.2 Banker's Algorithm` are detected in the page text.

```python
from vectorless_rag import TreeNavigator, get_llm, parse_path

tree = parse_path("my-dbms-notes.pdf")
nav = TreeNavigator(tree, get_llm("ollama", model="qwen2.5-coder:3b"))
ans = nav.answer("What does 2NF remove?")
print(ans.text, ans.retrieval.citations())
```

## Benchmark: vectorless tree vs BM25

`vrag eval` runs 36 questions over three sets of revision notes (Operating Systems, DBMS, Computer Networks).
17 questions use the same words as the notes (**direct**) and 19 use different words (**paraphrased**,
e.g. "a lift going up and down" for the elevator algorithm). A question counts as a hit when a short evidence
phrase from the notes appears in the retrieved text.

* **vectorless-tree**: the first section chosen by the navigator (hit@1) and all chosen sections.
* **bm25-top3**: classic RAG chunking (120-word windows, 30-word overlap) ranked with Okapi BM25; hit@1 is
  the top chunk, "in context" is any of the top 3.

| Retriever | All: hit@1 | Direct: hit@1 | Paraphrased: hit@1 | Evidence anywhere in context | Avg words sent to the LLM | LLM calls per question |
|---|---|---|---|---|---|---|
| Vectorless tree, mock (offline) | 64% | 88% | 42% | 69% | 71 | 2.1 |
| Vectorless tree, qwen2.5-coder:3b via Ollama | 69% | 94% | 47% | 69% | 62 | 2.1 |
| BM25 over 120-word chunks (top 3) | 75% | 88% | 63% | 92% | 348 | 0 |

Takeaways (honest ones):

- On **direct** questions the tree navigator with a 3B local model picks the exact right section 94% of the
  time and sends the answering model **about 5x less text** (around 60 words instead of about 350).
- On **paraphrased** questions a small model often opens a sibling section (for example "TCP" instead of
  "Congestion Control"), so BM25 top-3 still finds the evidence more often. Navigation quality grows with the
  model: better summaries and a stronger model are the two biggest levers (see "Ideas to extend it").
- BM25 top-3 sends roughly a third of each short document, so its "anywhere in context" score is generous.
  On a 300-page textbook the same top-3 is a tiny slice, while the tree still narrows chapter, then section.
- The mock navigator is purely lexical. It exists so the whole pipeline is deterministic and testable in CI,
  not to win benchmarks.

Reproduce:

```bash
vrag eval                                              # mock, offline, deterministic
vrag eval --llm ollama --model qwen2.5-coder:3b -v --out results.json --markdown report.md
```

## Project structure

```
Vectorless-RAG-Python/
├── vectorless_rag/
│   ├── text.py         # tokeniser, tiny stemmer, extractive summaries
│   ├── tree.py         # Node, Page, DocumentTree (JSON save/load, outline, page roll-up)
│   ├── parsers.py      # Markdown + PDF (bookmarks or numbered headings) -> DocumentTree
│   ├── llm.py          # OllamaLLM, MockLLM, ScriptedLLM, get_llm()
│   ├── navigator.py    # TreeNavigator: prompts, JSON parsing, tree search, answers with citations
│   ├── bm25.py         # fixed-size chunking + Okapi BM25 baseline
│   ├── evaluate.py     # metrics, summary table, JSON/Markdown reports
│   └── cli.py          # vrag index | tree | ask | bm25 | eval
├── data/
│   ├── notes/          # operating-systems.md, dbms.md, computer-networks.md
│   └── questions.jsonl # 36 questions with gold section and evidence phrase
├── examples/quickstart.py
├── tests/              # 119 offline tests (+ a tiny PDF writer for PDF fixtures)
└── .github/workflows/ci.yml
```

## Ideas to extend it

- Let the LLM write the node summaries once at index time (`node.summary`) instead of the extractive ones
- Add a "jump" move so the navigator can follow references like "see Section 3.2"
- Multi-document search: put several trees under one root and let the navigator pick the document first
- Hybrid: use BM25 over node summaries to shortlist branches before asking the LLM
- A Flask or Streamlit page that highlights the navigation path on the tree

## Notes on safe use

The navigator only reads the files you give it and talks to the Ollama URL you configure (localhost by default).
Answers come from a language model and can be wrong, so always check the cited section before you rely on it.

## License

MIT (c) 2026 Pardeep Patel. Built for [GetProjects](https://getprojects.org/), free final-year and mini projects with source code.
