"""Compare vectorless tree navigation with a chunk + BM25 baseline on a question set."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .bm25 import BM25Retriever
from .llm import LLM
from .navigator import TreeNavigator
from .parsers import parse_path
from .text import count_words, strip_markdown
from .tree import DocumentTree


@dataclass
class Question:
    id: str
    doc: str
    question: str
    section: str
    evidence: str
    type: str = "direct"


@dataclass
class Row:
    qid: str
    method: str
    type: str
    hit_at_1: bool
    hit_any: bool
    page_hit_at_1: bool
    section_hit: bool | None
    context_words: int
    llm_calls: int
    ms: float
    top: str


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", strip_markdown(text)).strip().lower()


def load_questions(path: str | Path) -> list[Question]:
    out = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            d = json.loads(line)
            out.append(
                Question(
                    **{k: d[k] for k in ("id", "doc", "question", "section", "evidence")}, type=d.get("type", "direct")
                )
            )
        except (KeyError, json.JSONDecodeError) as exc:
            raise ValueError(f"{path}:{i}: bad question line ({exc})") from exc
    return out


def _overlap(a1: int, a2: int, b1: int, b2: int) -> bool:
    return a1 <= b2 and b1 <= a2


def evaluate(
    questions: list[Question],
    notes_dir: str | Path,
    llm: LLM,
    k: int = 3,
    chunk_words: int = 120,
    overlap: int = 30,
    max_select: int = 2,
    progress=None,
) -> list[Row]:
    notes_dir = Path(notes_dir)
    trees: dict[str, DocumentTree] = {}
    bm25: dict[str, BM25Retriever] = {}
    rows: list[Row] = []
    for q in questions:
        if q.doc not in trees:
            trees[q.doc] = parse_path(notes_dir / q.doc)
            bm25[q.doc] = BM25Retriever(trees[q.doc], chunk_words, overlap)
        tree = trees[q.doc]
        gold = tree.find_title(q.section)
        if gold is None:
            raise ValueError(f"{q.id}: section {q.section!r} not found in {q.doc}")
        ev = normalize(q.evidence)

        # --- vectorless tree navigation
        nav = TreeNavigator(tree, llm, max_select=max_select)
        t0 = time.perf_counter()
        r = nav.retrieve(q.question)
        ms = (time.perf_counter() - t0) * 1000
        first = r.nodes[0] if r.nodes else None
        rows.append(
            Row(
                qid=q.id,
                method="vectorless-tree",
                type=q.type,
                hit_at_1=bool(first and ev in normalize(first.full_text())),
                hit_any=any(ev in normalize(n.full_text()) for n in r.nodes),
                page_hit_at_1=bool(
                    first and _overlap(first.start_page, first.end_page, gold.start_page, gold.end_page)
                ),
                section_hit=bool(first and first.node_id == gold.node_id),
                context_words=r.context_words,
                llm_calls=r.llm_calls,
                ms=round(ms, 2),
                top=f"[{first.node_id}] {first.title}" if first else "-",
            )
        )

        # --- BM25 over fixed-size chunks
        t0 = time.perf_counter()
        hits = bm25[q.doc].retrieve(q.question, k)
        ms = (time.perf_counter() - t0) * 1000
        top = hits[0][0] if hits else None
        rows.append(
            Row(
                qid=q.id,
                method=f"bm25-top{k}",
                type=q.type,
                hit_at_1=bool(top and ev in normalize(top.text)),
                hit_any=any(ev in normalize(c.text) for c, _ in hits),
                page_hit_at_1=bool(top and _overlap(top.start_page, top.end_page, gold.start_page, gold.end_page)),
                section_hit=None,
                context_words=sum(count_words(c.text) for c, _ in hits),
                llm_calls=0,
                ms=round(ms, 2),
                top=f"chunk {top.chunk_id} ({top.pages})" if top else "-",
            )
        )
        if progress:
            progress(q, rows[-2], rows[-1])
    return rows


def summarize_rows(rows: list[Row]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for method in dict.fromkeys(r.method for r in rows):
        for group in ["all"] + sorted({r.type for r in rows}):
            rs = [r for r in rows if r.method == method and (group == "all" or r.type == group)]
            if not rs:
                continue
            n = len(rs)
            sec = [r.section_hit for r in rs if r.section_hit is not None]
            out.setdefault(method, {})[group] = {
                "questions": n,
                "hit_at_1": round(sum(r.hit_at_1 for r in rs) / n, 3),
                "hit_any": round(sum(r.hit_any for r in rs) / n, 3),
                "page_hit_at_1": round(sum(r.page_hit_at_1 for r in rs) / n, 3),
                "section_accuracy": round(sum(sec) / len(sec), 3) if sec else None,
                "avg_context_words": round(sum(r.context_words for r in rs) / n, 1),
                "avg_llm_calls": round(sum(r.llm_calls for r in rs) / n, 2),
                "avg_ms": round(sum(r.ms for r in rs) / n, 2),
            }
    return out


def markdown_report(summary: dict[str, dict], llm_name: str) -> str:
    pct = lambda x: "-" if x is None else f"{100 * x:.0f}%"  # noqa: E731
    lines = [
        f"# Vectorless RAG vs BM25 (navigator LLM: {llm_name})",
        "",
        "| Method | Questions | Evidence hit@1 | Evidence in context | Page hit@1 | Section accuracy | Avg context words | LLM calls |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for method, groups in summary.items():
        for group, s in groups.items():
            label = method if group == "all" else f"{method} ({group})"
            lines.append(
                f"| {label} | {s['questions']} | {pct(s['hit_at_1'])} | {pct(s['hit_any'])} | "
                f"{pct(s['page_hit_at_1'])} | {pct(s['section_accuracy'])} | {s['avg_context_words']} | {s['avg_llm_calls']} |"
            )
    return "\n".join(lines) + "\n"


def run(
    notes_dir: str | Path,
    questions_path: str | Path,
    llm: LLM,
    out: str | Path | None = None,
    markdown: str | Path | None = None,
    **kwargs,
) -> dict:
    rows = evaluate(load_questions(questions_path), notes_dir, llm, **kwargs)
    summary = summarize_rows(rows)
    report = {"llm": getattr(llm, "name", "llm"), "summary": summary, "rows": [asdict(r) for r in rows]}
    if out:
        Path(out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if markdown:
        Path(markdown).write_text(markdown_report(summary, report["llm"]), encoding="utf-8")
    return report
