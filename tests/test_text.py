import pytest

from vectorless_rag.text import count_words, keywords, sentences, stem, strip_markdown, summarize, tokenize, words


@pytest.mark.parametrize(
    "word,expected",
    [
        ("scheduling", "schedul"),
        ("schedule", "schedul"),
        ("processes", "proces"),
        ("queries", "query"),
        ("allocation", "alloc"),
        ("running", "run"),
        ("faster", "fast"),
        ("cats", "cat"),
        ("is", "is"),
    ],
)
def test_stem(word, expected):
    assert stem(word) == expected


def test_stem_matches_related_forms():
    assert stem("scheduling") == stem("schedule") == stem("scheduled")
    assert stem("joins") == stem("join")


def test_words_and_tokenize_drop_stopwords():
    assert words("The CPU's Round-Robin queue") == ["the", "cpu's", "round-robin", "queue"]
    toks = tokenize("What is the convoy effect in FCFS?")
    assert "the" not in toks and "what" not in toks
    assert "convoy" in toks and stem("fcfs") in toks


def test_sentences_split():
    assert sentences("First one. Second one! Third? 4th here.") == ["First one.", "Second one!", "Third?", "4th here."]
    assert sentences("   ") == []


def test_strip_markdown():
    md = "**Bold** and `code` and [link](http://x) - item\n```\nprint(1)\n```\n| a | b |"
    out = strip_markdown(md)
    assert "**" not in out and "`" not in out and "http" not in out and "print" not in out
    assert "Bold" in out and "link" in out


def test_keywords_most_frequent_first():
    kw = keywords("Paging uses pages. Pages map to frames. Frames hold pages.", k=2)
    assert kw[0] == "paging" or kw[0] == "pages"
    assert len(kw) == 2


def test_summarize_is_deterministic_and_bounded():
    text = "Deadlock is a state where processes wait forever. " * 10
    s1, s2 = summarize(text, 20), summarize(text, 20)
    assert s1 == s2
    assert "Keywords:" in s1
    assert count_words(s1.split("Keywords:")[0]) <= 21


def test_summarize_empty():
    assert summarize("") == ""
