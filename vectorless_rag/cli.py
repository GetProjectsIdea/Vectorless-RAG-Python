"""Command line: vrag index | tree | ask | bm25 | eval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .bm25 import BM25Retriever
from .evaluate import markdown_report, run
from .llm import LLMError, get_llm
from .navigator import TreeNavigator
from .parsers import parse_path
from .tree import DocumentTree

HERE = Path(__file__).resolve().parent.parent
DEFAULT_NOTES = HERE / "data" / "notes"
DEFAULT_QUESTIONS = HERE / "data" / "questions.jsonl"


def load_tree(path: str) -> DocumentTree:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"No such file: {path}")
    return DocumentTree.load(p) if p.suffix.lower() == ".json" else parse_path(p)


def _llm_args(sp: argparse.ArgumentParser) -> None:
    sp.add_argument("--llm", choices=["mock", "ollama"], default="mock", help="navigator backend (default: mock)")
    sp.add_argument("--model", default=None, help="Ollama model, e.g. qwen2.5:1.5b or llama3.2:3b")
    sp.add_argument("--host", default=None, help="Ollama host (default http://localhost:11434)")
    sp.add_argument("--timeout", type=float, default=120.0, help="seconds to wait for each LLM reply")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="vrag", description="Vectorless RAG: tree retrieval over your notes, no embeddings."
    )
    ap.add_argument("--version", action="version", version=f"vrag {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("index", help="build a section tree from .md/.txt/.pdf and save it as JSON")
    sp.add_argument("file")
    sp.add_argument("-o", "--out", help="output JSON (default: <file>.tree.json)")
    sp.add_argument("--no-text", action="store_true", help="store only titles, pages and summaries")

    sp = sub.add_parser("tree", help="print the table-of-contents tree")
    sp.add_argument("file")
    sp.add_argument("--summaries", action="store_true")

    sp = sub.add_parser("ask", help="answer a question by navigating the tree")
    sp.add_argument("file")
    sp.add_argument("question")
    _llm_args(sp)
    sp.add_argument("--max-select", type=int, default=2)
    sp.add_argument("--json", action="store_true", help="print the answer, citations and path as JSON")

    sp = sub.add_parser("bm25", help="baseline: top-k BM25 chunks for a question")
    sp.add_argument("file")
    sp.add_argument("question")
    sp.add_argument("-k", type=int, default=3)

    sp = sub.add_parser("eval", help="vectorless tree vs BM25 on a question set")
    sp.add_argument("--notes", default=str(DEFAULT_NOTES))
    sp.add_argument("--questions", default=str(DEFAULT_QUESTIONS))
    _llm_args(sp)
    sp.add_argument("-k", type=int, default=3, help="BM25 chunks to keep")
    sp.add_argument("--chunk-words", type=int, default=120)
    sp.add_argument("--max-select", type=int, default=2)
    sp.add_argument("--out", help="write per-question results as JSON")
    sp.add_argument("--markdown", help="write the summary table as Markdown")
    sp.add_argument("-v", "--verbose", action="store_true", help="print one line per question to stderr")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "index":
            tree = load_tree(args.file)
            out = args.out or str(Path(args.file).with_suffix("")) + ".tree.json"
            tree.save(out, include_text=not args.no_text)
            s = tree.stats()
            print(
                f"Indexed '{s['title']}': {s['sections']} sections ({s['leaves']} leaves), "
                f"{s['pages']} pages, depth {s['depth']} -> {out}"
            )
        elif args.cmd == "tree":
            print(load_tree(args.file).outline(show_summary=args.summaries))
        elif args.cmd == "ask":
            tree = load_tree(args.file)
            nav = TreeNavigator(
                tree, get_llm(args.llm, args.model, args.host, args.timeout), max_select=args.max_select
            )
            ans = nav.answer(args.question)
            if args.json:
                print(json.dumps(ans.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Q: {ans.question}")
                for step in ans.retrieval.steps:
                    where = "Contents" if step.node_id == "0" else step.title
                    print(
                        f"  {where} -> {', '.join(step.selected) or 'none'}"
                        + (f"  ({step.reason})" if step.reason else "")
                    )
                print(f"A: {ans.text}")
                for c in ans.retrieval.citations():
                    print(f"   source: {c}")
                print(f"   llm calls: {ans.retrieval.llm_calls}, context words: {ans.retrieval.context_words}")
        elif args.cmd == "bm25":
            for chunk, score in BM25Retriever(load_tree(args.file)).retrieve(args.question, args.k):
                print(f"[{score:6.2f}] chunk {chunk.chunk_id} ({chunk.pages}): {chunk.text[:110]}...")
        elif args.cmd == "eval":
            llm = get_llm(args.llm, args.model, args.host, args.timeout)

            def progress(q, tree_row, bm_row):
                mark = lambda ok: "ok " if ok else "-- "  # noqa: E731
                print(
                    f"{q.id:7} tree {mark(tree_row.hit_at_1)}{tree_row.top[:38]:38} bm25 {mark(bm_row.hit_at_1)}",
                    file=sys.stderr,
                    flush=True,
                )

            rep = run(
                args.notes,
                args.questions,
                llm,
                out=args.out,
                markdown=args.markdown,
                k=args.k,
                chunk_words=args.chunk_words,
                max_select=args.max_select,
                progress=progress if args.verbose else None,
            )
            print(markdown_report(rep["summary"], rep["llm"]), end="")
    except (FileNotFoundError, ValueError, LLMError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
