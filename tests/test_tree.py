import json

import pytest

from vectorless_rag.tree import DocumentTree, Node


def test_walk_and_sections(sample_tree):
    ids = [n.node_id for n in sample_tree.walk()]
    assert ids[0] == "0"
    assert ids[1:] == [n.node_id for n in sample_tree.sections()]
    assert [n.node_id for n in sample_tree.leaves()] == ["1.1", "2.1", "2.2", "3"]


def test_get_and_missing(sample_tree):
    assert sample_tree.get("2.1").title == "2.1 Doubly Linked Lists"
    with pytest.raises(KeyError):
        sample_tree.get("9.9")


def test_find_title_case_insensitive(sample_tree):
    assert sample_tree.find_title("3 hash tables").node_id == "3"
    assert sample_tree.find_title("nope") is None


def test_path_to(sample_tree):
    assert [n.node_id for n in sample_tree.path_to("2.2")] == ["2", "2.2"]
    assert sample_tree.path_to("0") == []
    with pytest.raises(KeyError):
        sample_tree.path_to("7")


def test_page_text(sample_tree):
    assert "Circular" in sample_tree.page_text(3, 3)
    assert "Circular" not in sample_tree.page_text(1, 2)


def test_json_roundtrip(sample_tree, tmp_path):
    f = tmp_path / "t.json"
    sample_tree.save(f)
    loaded = DocumentTree.load(f)
    assert loaded.to_dict() == sample_tree.to_dict()
    assert json.loads(f.read_text())["root"]["children"][0]["title"] == "1 Arrays"


def test_save_without_text(sample_tree, tmp_path):
    f = tmp_path / "slim.json"
    sample_tree.save(f, include_text=False)
    d = json.loads(f.read_text())
    assert "pages" not in d and "text" not in d["root"]["children"][0]
    slim = DocumentTree.load(f)
    assert slim.get("2.1").summary == sample_tree.get("2.1").summary


def test_outline_and_stats(sample_tree):
    out = sample_tree.outline()
    assert out.splitlines()[0] == "Data Structures (pp. 1-3)"
    assert "  [2.1] 2.1 Doubly Linked Lists (p. 2)" in out
    assert "Keywords" in sample_tree.outline(show_summary=True, width=400)
    s = sample_tree.stats()
    assert s == {**s, "sections": 6, "leaves": 4, "depth": 2, "pages": 3}


def test_node_pages_label():
    assert Node("1", "a", 1, 2, 2).pages == "p. 2"
    assert Node("1", "a", 1, 2, 5).pages == "pp. 2-5"


def test_finalize_rolls_up_pages_and_summaries():
    leaf = Node("1.1", "Leaf", 2, 4, 6, text="Leaf text about stacks and queues and more words here to summarise.")
    parent = Node("1", "Parent", 1, 1, 1, children=[leaf])
    tree = DocumentTree("T", Node("0", "T", 0, 1, 1, children=[parent])).finalize()
    assert (parent.start_page, parent.end_page) == (1, 6)
    assert tree.root.end_page == 6
    assert "stacks" in parent.summary  # short parent text falls back to subtree text
