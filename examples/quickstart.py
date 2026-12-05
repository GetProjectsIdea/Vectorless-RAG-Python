"""Vectorless RAG in ~15 lines: build the tree, navigate it, answer with citations.

Run:  python examples/quickstart.py            (offline mock navigator)
      python examples/quickstart.py ollama     (local model through Ollama)
"""

import sys
from pathlib import Path

from vectorless_rag import TreeNavigator, get_llm, parse_path

notes = Path(__file__).resolve().parent.parent / "data" / "notes" / "dbms.md"
tree = parse_path(notes)
print(tree.outline(), "\n")

backend = sys.argv[1] if len(sys.argv) > 1 else "mock"
nav = TreeNavigator(tree, get_llm(backend, model="qwen2.5-coder:3b"))
answer = nav.answer("What does 2NF remove?")

for step in answer.retrieval.steps:
    print(f"at '{step.title}' the navigator opened {step.selected}")
print("\nAnswer:", answer.text)
print("Sources:", ", ".join(answer.retrieval.citations()))
