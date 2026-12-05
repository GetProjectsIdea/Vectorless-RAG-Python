"""Vectorless RAG: PageIndex-style tree retrieval for study notes, no embeddings."""

from .bm25 import BM25, BM25Retriever, chunk_pages
from .llm import LLM, MockLLM, OllamaLLM, get_llm
from .navigator import Answer, Retrieval, TreeNavigator
from .parsers import parse_markdown, parse_path, parse_pdf
from .tree import DocumentTree, Node, Page

__version__ = "1.0.0"

__all__ = [
    "BM25",
    "BM25Retriever",
    "chunk_pages",
    "LLM",
    "MockLLM",
    "OllamaLLM",
    "get_llm",
    "Answer",
    "Retrieval",
    "TreeNavigator",
    "parse_markdown",
    "parse_pdf",
    "parse_path",
    "DocumentTree",
    "Node",
    "Page",
    "__version__",
]
