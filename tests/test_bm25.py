import pytest

from vectorless_rag.bm25 import BM25, BM25Retriever, chunk_pages


def test_chunk_pages_windows_and_pages(os_tree):
    chunks = chunk_pages(os_tree, chunk_words=100, overlap=20)
    assert len(chunks) > 5
    assert all(len(c.text.split()) <= 100 for c in chunks)
    assert chunks[0].start_page == 1
    assert chunks[-1].end_page == 7
    a, b = chunks[0].text.split(), chunks[1].text.split()
    assert a[-20:] == b[:20]  # overlap


@pytest.mark.parametrize("words,overlap", [(0, 0), (50, 50), (50, -1)])
def test_chunk_pages_bad_args(os_tree, words, overlap):
    with pytest.raises(ValueError):
        chunk_pages(os_tree, words, overlap)


def test_chunk_labels(os_tree):
    c = chunk_pages(os_tree, 2000, 0)[0]
    assert c.pages == "pp. 1-7"


def test_bm25_ranks_matching_doc_first():
    docs = [["cat", "sat"], ["dog", "barked", "dog"], ["bird", "sang"]]
    bm = BM25(docs)
    assert bm.top(["dog"], 1)[0][0] == 1
    assert bm.score(["fish"], 0) == 0.0


def test_bm25_rare_terms_weigh_more():
    docs = [["common", "rare"], ["common"], ["common"]]
    bm = BM25(docs)
    assert bm.idf["rare"] > bm.idf["common"]


def test_bm25_empty_corpus():
    assert BM25([]).top(["x"]) == []


def test_retriever_finds_section(os_tree):
    hits = BM25Retriever(os_tree).retrieve("Belady's anomaly page faults frames", k=3)
    assert len(hits) == 3
    assert "Belady" in hits[0][0].text
    assert hits[0][1] >= hits[1][1] >= hits[2][1]
