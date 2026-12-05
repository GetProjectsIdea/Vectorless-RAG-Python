import pytest

from vectorless_rag.parsers import _pdf_heading, parse_markdown, parse_path, split_markdown_pages


def test_single_h1_becomes_title(sample_tree):
    assert sample_tree.title == "Data Structures"
    assert [n.title for n in sample_tree.root.children] == ["1 Arrays", "2 Linked Lists", "3 Hash Tables"]


def test_nesting_and_ids(sample_tree):
    lists = sample_tree.get("2")
    assert [c.node_id for c in lists.children] == ["2.1", "2.2"]
    assert all(c.level == 2 for c in lists.children)
    assert sample_tree.get("1.1").title == "1.1 Dynamic Arrays"


def test_page_markers_and_rollup(sample_tree):
    assert sample_tree.get("1").pages == "p. 1"
    assert (sample_tree.get("2.2").start_page, sample_tree.get("2.2").end_page) == (3, 3)
    lists = sample_tree.get("2")
    assert (lists.start_page, lists.end_page) == (2, 3)
    assert (sample_tree.root.start_page, sample_tree.root.end_page) == (1, 3)
    assert [p.number for p in sample_tree.pages] == [1, 2, 3]


def test_section_text_excludes_children(sample_tree):
    node = sample_tree.get("2")
    assert "pointer to the next node" in node.text
    assert "previous node" not in node.text
    assert "previous node" in node.full_text()


def test_summaries_present(sample_tree):
    for n in sample_tree.sections():
        assert n.summary, n.title


def test_multiple_h1_are_sections():
    t = parse_markdown("# A\ntext a\n# B\ntext b\n", title="Notes")
    assert t.title == "Notes"
    assert [n.title for n in t.root.children] == ["A", "B"]


def test_text_before_first_heading_becomes_introduction():
    t = parse_markdown("Some intro words here.\n\n## Topic\nBody.\n")
    assert t.root.children[0].title == "Introduction"
    assert "intro words" in t.root.children[0].text
    assert t.root.children[1].title == "Topic"


def test_skipped_heading_levels_still_nest():
    t = parse_markdown("# T\n## A\n#### Deep\ntext\n## B\nmore\n")
    a = t.root.children[0]
    assert a.children[0].title == "Deep" and a.children[0].level == 2
    assert t.root.children[1].title == "B"


def test_headings_inside_code_fences_ignored():
    t = parse_markdown("# T\n## Real\n```\n# not a heading\n```\n")
    assert [n.title for n in t.sections()] == ["Real"]
    assert "# not a heading" in t.get("1").text


def test_form_feed_pages():
    lines = split_markdown_pages("## A\none\f## B\ntwo")
    assert lines[0][0] == 1 and lines[-1][0] == 2
    t = parse_markdown("## A\none\f## B\ntwo")
    assert t.get("2").start_page == 2


def test_auto_pages_by_word_count():
    para = " ".join(["word"] * 60)
    md = "## A\n" + "\n\n".join([para] * 6)
    t = parse_markdown(md, words_per_page=100)
    assert len(t.pages) >= 3
    assert t.get("1").end_page == len(t.pages)


def test_empty_document():
    t = parse_markdown("")
    assert t.sections() == []
    assert t.title == "Document"


@pytest.mark.parametrize(
    "line,expected",
    [
        ("2 CPU Scheduling", (1, "2 CPU Scheduling")),
        ("2.3 Page Replacement", (2, "2.3 Page Replacement")),
        ("1.2.1 Inner Topic", (3, "1.2.1 Inner Topic")),
        ("3. Deadlocks", (1, "3 Deadlocks")),
        ("12 apples are red", None),
        ("2 This sentence ends with a dot.", None),
        ("Introduction", None),
    ],
)
def test_pdf_heading_heuristic(line, expected):
    assert _pdf_heading(line) == expected


@pytest.mark.parametrize("name,sections", [("operating-systems.md", 18), ("dbms.md", 16), ("computer-networks.md", 17)])
def test_sample_notes_parse(name, sections):
    from conftest import NOTES

    t = parse_path(NOTES / name)
    assert len(t.sections()) == sections
    assert t.stats()["depth"] == 2
    assert all(n.start_page <= n.end_page for n in t.sections())


def test_parse_path_rejects_unknown(tmp_path):
    f = tmp_path / "notes.docx"
    f.write_text("x")
    with pytest.raises(ValueError):
        parse_path(f)


def test_parse_path_txt(tmp_path):
    f = tmp_path / "n.txt"
    f.write_text("## Alpha\nalpha body\n")
    assert parse_path(f).get("1").title == "Alpha"
