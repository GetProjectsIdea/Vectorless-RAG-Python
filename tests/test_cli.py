import json

import pytest
from conftest import NOTES

from vectorless_rag.cli import build_parser, main

OS = str(NOTES / "operating-systems.md")


def test_index_and_tree(tmp_path, capsys):
    out = tmp_path / "os.json"
    assert main(["index", OS, "-o", str(out)]) == 0
    assert "18 sections (13 leaves), 7 pages" in capsys.readouterr().out
    assert main(["tree", str(out)]) == 0
    text = capsys.readouterr().out
    assert "[3.2] 3.2 Banker's Algorithm (p. 4)" in text


def test_index_default_name_and_no_text(tmp_path, capsys):
    src = tmp_path / "n.md"
    src.write_text("## A\nalpha text here.\n")
    assert main(["index", str(src), "--no-text"]) == 0
    d = json.loads((tmp_path / "n.tree.json").read_text())
    assert "pages" not in d


def test_tree_with_summaries(capsys):
    assert main(["tree", OS, "--summaries"]) == 0
    assert "     A process is a program in execution." in capsys.readouterr().out


def test_ask_text_output(capsys):
    assert main(["ask", OS, "Which page replacement algorithm shows Belady's anomaly?"]) == 0
    out = capsys.readouterr().out
    assert "Contents -> 4" in out
    assert "source: [4.3] 4.3 Virtual Memory and Page Replacement (p. 6)" in out
    assert "llm calls: 3" in out


def test_ask_json_output(capsys):
    assert main(["ask", OS, "What does the TLB cache in paging?", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["citations"][0] == "[4.1] 4.1 Paging (p. 5)"


def test_bm25_command(capsys):
    assert main(["bm25", OS, "elevator algorithm", "-k", "2"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 and "chunk" in lines[0]


def test_eval_command(tmp_path, capsys):
    assert main(["eval", "--markdown", str(tmp_path / "r.md"), "--out", str(tmp_path / "r.json")]) == 0
    out = capsys.readouterr().out
    assert "navigator LLM: mock" in out and "vectorless-tree" in out
    assert (tmp_path / "r.md").exists() and (tmp_path / "r.json").exists()


def test_eval_verbose_progress(capsys):
    assert main(["eval", "-v"]) == 0
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 36 and err[0].startswith("os-01   tree ok ")


def test_missing_file_error(capsys):
    assert main(["tree", "nope.md"]) == 2
    assert "No such file" in capsys.readouterr().err


def test_ollama_unreachable_is_clean_error(capsys):
    assert main(["ask", OS, "x?", "--llm", "ollama", "--host", "http://127.0.0.1:9"]) == 2
    assert "Cannot reach Ollama" in capsys.readouterr().err


def test_version_and_required_command(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    assert "vrag 1.0.0" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        build_parser().parse_args([])
