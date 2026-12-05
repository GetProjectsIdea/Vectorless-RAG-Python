"""The section tree: the 'index' of vectorless RAG.

Every node is a section of the document with a title, a page range and a short summary.
Navigating the tree is like using the table of contents of a textbook.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .text import count_words, keywords, summarize


@dataclass
class Page:
    number: int
    text: str


@dataclass
class Node:
    node_id: str
    title: str
    level: int
    start_page: int
    end_page: int
    text: str = ""
    summary: str = ""
    children: list[Node] = field(default_factory=list)

    @property
    def pages(self) -> str:
        if self.start_page == self.end_page:
            return f"p. {self.start_page}"
        return f"pp. {self.start_page}-{self.end_page}"

    @property
    def is_leaf(self) -> bool:
        return not self.children

    def walk(self) -> Iterator[Node]:
        yield self
        for child in self.children:
            yield from child.walk()

    def full_text(self) -> str:
        """Own text plus the text of every descendant, in reading order."""
        parts = [self.text] if self.text.strip() else []
        for child in self.children:
            body = child.full_text()
            parts.append(f"{child.title}\n{body}" if body else child.title)
        return "\n\n".join(p for p in parts if p.strip())

    def to_dict(self, include_text: bool = True) -> dict:
        d = {
            "node_id": self.node_id,
            "title": self.title,
            "level": self.level,
            "start_page": self.start_page,
            "end_page": self.end_page,
            "summary": self.summary,
        }
        if include_text:
            d["text"] = self.text
        d["children"] = [c.to_dict(include_text) for c in self.children]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Node:
        return cls(
            node_id=str(d["node_id"]),
            title=d["title"],
            level=int(d["level"]),
            start_page=int(d["start_page"]),
            end_page=int(d["end_page"]),
            text=d.get("text", ""),
            summary=d.get("summary", ""),
            children=[cls.from_dict(c) for c in d.get("children", [])],
        )


@dataclass
class DocumentTree:
    title: str
    root: Node
    pages: list[Page] = field(default_factory=list)
    source: str = ""

    # ---- lookups -------------------------------------------------------
    def walk(self) -> Iterator[Node]:
        return self.root.walk()

    def sections(self) -> list[Node]:
        """All nodes except the synthetic root."""
        return [n for n in self.walk() if n is not self.root]

    def leaves(self) -> list[Node]:
        return [n for n in self.sections() if n.is_leaf]

    def get(self, node_id: str) -> Node:
        for n in self.walk():
            if n.node_id == node_id:
                return n
        raise KeyError(node_id)

    def find_title(self, title: str) -> Node | None:
        t = title.strip().lower()
        for n in self.sections():
            if n.title.strip().lower() == t:
                return n
        return None

    def path_to(self, node_id: str) -> list[Node]:
        """Root-to-node path (root excluded)."""

        def rec(node: Node, trail: list[Node]) -> list[Node] | None:
            if node.node_id == node_id:
                return trail
            for c in node.children:
                found = rec(c, trail + [c])
                if found is not None:
                    return found
            return None

        found = rec(self.root, [])
        if found is None:
            raise KeyError(node_id)
        return found

    def page_text(self, start: int, end: int) -> str:
        return "\n".join(p.text for p in self.pages if start <= p.number <= end)

    # ---- building helpers ----------------------------------------------
    def finalize(self, summary_words: int = 40) -> DocumentTree:
        """Roll page ranges up from children and (re)compute deterministic summaries."""

        def rollup(node: Node) -> None:
            for c in node.children:
                rollup(c)
            if node.children:
                node.start_page = min([node.start_page] + [c.start_page for c in node.children])
                node.end_page = max([node.end_page] + [c.end_page for c in node.children])
            if not node.summary:
                basis = node.text if count_words(node.text) >= 12 else node.full_text()
                node.summary = summarize(basis, summary_words)
                if node.children:
                    # A parent's keywords describe its whole subtree, so the navigator can
                    # see that "Belady" lives somewhere under "Memory Management".
                    head = node.summary.split(" Keywords: ")[0]
                    kw = keywords(node.full_text(), 10)
                    node.summary = (head + " " if head else "") + "Keywords: " + ", ".join(kw) + "."

        rollup(self.root)
        return self

    # ---- output ----------------------------------------------------------
    def outline(self, show_summary: bool = False, width: int = 100) -> str:
        lines = [f"{self.title} ({self.root.pages})"]
        for n in self.sections():
            indent = "  " * (n.level - 1)
            lines.append(f"{indent}[{n.node_id}] {n.title} ({n.pages})")
            if show_summary and n.summary:
                s = n.summary if len(n.summary) <= width else n.summary[: width - 3] + "..."
                lines.append(f"{indent}     {s}")
        return "\n".join(lines)

    def stats(self) -> dict:
        secs = self.sections()
        return {
            "title": self.title,
            "pages": len(self.pages),
            "sections": len(secs),
            "leaves": len([n for n in secs if n.is_leaf]),
            "depth": max((n.level for n in secs), default=0),
            "words": sum(count_words(p.text) for p in self.pages),
        }

    def to_dict(self, include_text: bool = True) -> dict:
        d = {"title": self.title, "source": self.source, "root": self.root.to_dict(include_text)}
        if include_text:
            d["pages"] = [{"number": p.number, "text": p.text} for p in self.pages]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> DocumentTree:
        return cls(
            title=d["title"],
            root=Node.from_dict(d["root"]),
            pages=[Page(int(p["number"]), p["text"]) for p in d.get("pages", [])],
            source=d.get("source", ""),
        )

    def save(self, path: str | Path, include_text: bool = True) -> None:
        Path(path).write_text(json.dumps(self.to_dict(include_text), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> DocumentTree:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
