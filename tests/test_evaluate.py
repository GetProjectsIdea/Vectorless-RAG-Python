import json

import pytest
from conftest import NOTES, QUESTIONS

from vectorless_rag.evaluate import Question, evaluate, load_questions, markdown_report, normalize, run, summarize_rows
from vectorless_rag.llm import MockLLM, ScriptedLLM
from vectorless_rag.parsers import parse_path


def test_dataset_is_consistent():
    qs = load_questions(QUESTIONS)
    assert len(qs) == 36
    assert len({q.id for q in qs}) == 36
    assert {q.type for q in qs} == {"direct", "paraphrased"}
    trees = {}
    for q in qs:
        tree = trees.setdefault(q.doc, parse_path(NOTES / q.doc))
        node = tree.find_title(q.section)
        assert node is not None, q.id
        assert normalize(q.evidence) in normalize(node.full_text()), q.id


def test_load_questions_errors(tmp_path):
    f = tmp_path / "q.jsonl"
    f.write_text('# comment\n\n{"id": "a"}\n')
    with pytest.raises(ValueError, match="q.jsonl:3"):
        load_questions(f)


def test_normalize():
    assert normalize("  **Hold**  and\nwait ") == "hold and wait"


def test_evaluate_rows_and_summary():
    qs = load_questions(QUESTIONS)[:6]
    rows = evaluate(qs, NOTES, MockLLM())
    assert len(rows) == 12
    assert {r.method for r in rows} == {"vectorless-tree", "bm25-top3"}
    s = summarize_rows(rows)
    for method in s.values():
        for g in method.values():
            assert 0 <= g["hit_at_1"] <= g["hit_any"] <= 1
    assert s["bm25-top3"]["all"]["avg_llm_calls"] == 0
    assert s["vectorless-tree"]["all"]["section_accuracy"] is not None
    assert s["bm25-top3"]["all"]["section_accuracy"] is None


def test_full_mock_eval_is_reproducible():
    a = summarize_rows(evaluate(load_questions(QUESTIONS), NOTES, MockLLM()))
    b = summarize_rows(evaluate(load_questions(QUESTIONS), NOTES, MockLLM()))
    strip = lambda s: {
        m: {g: {k: v for k, v in d.items() if k != "avg_ms"} for g, d in x.items()} for m, x in s.items()
    }  # noqa: E731
    assert strip(a) == strip(b)
    tree, bm = a["vectorless-tree"]["all"], a["bm25-top3"]["all"]
    assert tree["avg_context_words"] < bm["avg_context_words"]  # tree sends far less text
    assert tree["hit_at_1"] >= 0.5 and bm["hit_any"] >= 0.8


def test_perfect_navigator_scores_100(tmp_path):
    q = [
        Question(
            "x", "operating-systems.md", "q?", "3.2 Banker's Algorithm", "checks whether the resulting state is safe"
        )
    ]
    llm = ScriptedLLM(['{"selected": ["3"]}', '{"selected": ["3.2"]}'])
    s = summarize_rows(evaluate(q, NOTES, llm))
    assert s["vectorless-tree"]["all"]["hit_at_1"] == 1.0
    assert s["vectorless-tree"]["all"]["section_accuracy"] == 1.0


def test_unknown_gold_section():
    q = [Question("x", "dbms.md", "q?", "9 Nowhere", "x")]
    with pytest.raises(ValueError, match="not found"):
        evaluate(q, NOTES, MockLLM())


def test_run_writes_outputs(tmp_path):
    rep = run(NOTES, QUESTIONS, MockLLM(), out=tmp_path / "r.json", markdown=tmp_path / "r.md")
    assert rep["llm"] == "mock"
    saved = json.loads((tmp_path / "r.json").read_text())
    assert len(saved["rows"]) == 72
    md = (tmp_path / "r.md").read_text()
    assert "| vectorless-tree | 36 |" in md and "| bm25-top3 | 36 |" in md


def test_markdown_report_formats_percent():
    md = markdown_report(
        {
            "m": {
                "all": {
                    "questions": 2,
                    "hit_at_1": 0.5,
                    "hit_any": 1.0,
                    "page_hit_at_1": 0.5,
                    "section_accuracy": None,
                    "avg_context_words": 10.0,
                    "avg_llm_calls": 0,
                }
            }
        },
        "mock",
    )
    assert "| m | 2 | 50% | 100% | 50% | - | 10.0 | 0 |" in md
