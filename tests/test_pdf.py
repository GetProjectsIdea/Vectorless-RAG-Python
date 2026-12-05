import pytest

pytest.importorskip("pypdf")

from pdfmaker import make_pdf  # noqa: E402

from vectorless_rag.parsers import parse_path, parse_pdf  # noqa: E402

PAGES = [
    [
        "1 Sorting",
        "Sorting arranges items in order. Bubble sort swaps neighbours.",
        "1.1 Merge Sort",
        "Merge sort splits the list and merges halves in O(n log n) time.",
    ],
    ["1.2 Quick Sort", "Quick sort picks a pivot and partitions the array."],
    ["2 Searching", "Binary search halves a sorted array each step."],
]


def test_pdf_numbered_headings(tmp_path):
    pdf = make_pdf(tmp_path / "algo.pdf", PAGES, title="Algorithms Notes")
    t = parse_pdf(pdf)
    assert t.title == "Algorithms Notes"
    assert [n.title for n in t.sections()] == ["1 Sorting", "1.1 Merge Sort", "1.2 Quick Sort", "2 Searching"]
    assert t.get("1").pages == "pp. 1-2"
    assert t.get("2").pages == "p. 3"
    assert "pivot" in t.get("1.2").text
    assert len(t.pages) == 3


def test_pdf_outline_bookmarks(tmp_path):
    pages = [["Sorting", "Sorting arranges items."], ["Merge sort splits the list."], ["Binary search halves it."]]
    pdf = make_pdf(tmp_path / "b.pdf", pages, outline=[("Sorting", 0, 1), ("Merge Sort", 1, 2), ("Searching", 2, 1)])
    t = parse_pdf(pdf)
    assert [(n.node_id, n.title) for n in t.sections()] == [("1", "Sorting"), ("1.1", "Merge Sort"), ("2", "Searching")]
    assert t.get("1").text == "Sorting arranges items."
    assert t.get("1.1").pages == "p. 2"


def test_pdf_outline_can_be_disabled(tmp_path):
    pages = [["1 Alpha Topic", "alpha text."], ["2 Beta Topic", "beta text."]]
    pdf = make_pdf(tmp_path / "c.pdf", pages, outline=[("Only One", 0, 1)])
    assert [n.title for n in parse_pdf(pdf, use_outline=False).sections()] == ["1 Alpha Topic", "2 Beta Topic"]
    assert [n.title for n in parse_pdf(pdf).sections()] == ["Only One"]


def test_parse_path_dispatches_pdf(tmp_path):
    pdf = make_pdf(tmp_path / "my-notes.pdf", PAGES)
    t = parse_path(pdf)
    assert t.title == "My Notes"
    assert t.source.endswith("my-notes.pdf")
