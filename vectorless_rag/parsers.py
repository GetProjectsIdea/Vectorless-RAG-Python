"""Turn Markdown or PDF notes into a DocumentTree (title, page range, summary per section)."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from .tree import DocumentTree, Node, Page

PAGE_MARKER = re.compile(r"^\s*<!--\s*page\s*(\d+)\s*-->\s*$", re.I)
MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
PDF_HEADING = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+([A-Z][A-Za-z0-9 ,:;&()'/+-]{2,80})$")

Line = tuple[int, str]  # (page number, text)
HeadingFn = Callable[[str], "tuple[int, str] | None"]


# --------------------------------------------------------------------------- pages
def split_markdown_pages(text: str, words_per_page: int = 350) -> list[Line]:
    """Assign each line a page number.

    Uses ``<!-- page N -->`` markers or form feeds when present, otherwise starts a new
    page roughly every ``words_per_page`` words (only at line boundaries).
    """
    raw = text.replace("\r\n", "\n").split("\n")
    has_markers = any(PAGE_MARKER.match(x) for x in raw) or "\f" in text
    out: list[Line] = []
    page, count, in_code = 1, 0, False
    for line in raw:
        m = PAGE_MARKER.match(line)
        if m:
            page = int(m.group(1))
            continue
        if "\f" in line:
            pieces = line.split("\f")
            for i, piece in enumerate(pieces):
                if i:
                    page += 1
                if piece.strip():
                    out.append((page, piece))
            continue
        if line.strip().startswith("```"):
            in_code = not in_code
        if not has_markers and not in_code and count >= words_per_page and MD_HEADING.match(line) is None:
            if not line.strip():
                page += 1
                count = 0
        out.append((page, line))
        count += len(line.split())
    return out


def _md_heading(line: str) -> tuple[int, str] | None:
    m = MD_HEADING.match(line)
    if not m:
        return None
    return len(m.group(1)), m.group(2).strip()


def _pdf_heading(line: str) -> tuple[int, str] | None:
    m = PDF_HEADING.match(line.strip())
    if not m or line.strip().endswith((".", ",")):
        return None
    number = m.group(1)
    return number.count(".") + 1, f"{number} {m.group(2).strip()}"


# --------------------------------------------------------------------------- builder
def build_tree(
    lines: list[Line], heading: HeadingFn, title: str = "", source: str = "", summary_words: int = 40
) -> DocumentTree:
    """Stack-based builder shared by the Markdown and PDF parsers."""
    in_code = False
    found: list[tuple[int, int, str]] = []  # (line index, raw level, title)
    for i, (_, text) in enumerate(lines):
        if text.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        h = heading(text)
        if h:
            found.append((i, h[0], h[1]))

    # A single top-level heading at the very top is the document title.
    top_level = min((x[1] for x in found), default=1)
    level_ones = [f for f in found if f[1] == top_level]
    body_before = any(t.strip() for _, t in lines[: found[0][0]]) if found else True
    if (
        found
        and len(found) > 1
        and len(level_ones) == 1
        and level_ones[0] is found[0]
        and not body_before
        and found[0][1] == 1
    ):
        title = title or found[0][2]
        found = found[1:]
        start_line = level_ones[0][0] + 1
    else:
        start_line = 0

    first_page = lines[0][0] if lines else 1
    last_page = lines[-1][0] if lines else 1
    root = Node("0", title or "Document", 0, first_page, last_page)
    stack: list[tuple[int, Node]] = [(0, root)]  # (raw level, node)
    counters: dict[str, int] = {}
    heading_at = {i: (lvl, t) for i, lvl, t in found}
    current = root
    body: dict[str, list[Line]] = {root.node_id: []}

    def new_child(parent: Node, raw_level: int, t: str, page: int) -> Node:
        counters[parent.node_id] = counters.get(parent.node_id, 0) + 1
        nid = str(counters[parent.node_id]) if parent is root else f"{parent.node_id}.{counters[parent.node_id]}"
        node = Node(nid, t, parent.level + 1, page, page)
        parent.children.append(node)
        body[nid] = []
        return node

    for i in range(start_line, len(lines)):
        page, text = lines[i]
        if i in heading_at:
            raw_level, t = heading_at[i]
            while len(stack) > 1 and stack[-1][0] >= raw_level:
                stack.pop()
            current = new_child(stack[-1][1], raw_level, t, page)
            stack.append((raw_level, current))
            continue
        if not text.strip() and not body[current.node_id]:
            continue
        if current is root and text.strip() and not root.children:
            current = new_child(root, 1, "Introduction", page)
            stack.append((min((x[1] for x in found), default=1), current))
        elif current is root and text.strip():
            continue  # unreachable in practice: text after a heading belongs to that heading
        body[current.node_id].append((page, text))

    for node in root.walk():
        content = body.get(node.node_id, [])
        while content and not content[-1][1].strip():
            content.pop()
        node.text = "\n".join(t for _, t in content).strip()
        if content:
            node.end_page = max(node.end_page, max(p for p, _ in content))

    pages: dict[int, list[str]] = {}
    for p, t in lines:
        pages.setdefault(p, []).append(t)
    tree = DocumentTree(
        title=root.title,
        root=root,
        source=source,
        pages=[Page(n, "\n".join(ts).strip()) for n, ts in sorted(pages.items())],
    )
    return tree.finalize(summary_words)


# --------------------------------------------------------------------------- public API
def parse_markdown(
    text: str, title: str = "", source: str = "", words_per_page: int = 350, summary_words: int = 40
) -> DocumentTree:
    lines = split_markdown_pages(text, words_per_page)
    return build_tree(lines, _md_heading, title=title, source=source, summary_words=summary_words)


def _pdf_outline(reader) -> list[tuple[int, str, int]]:
    """Flatten a pypdf outline into (depth, title, page index)."""
    out: list[tuple[int, str, int]] = []

    def rec(items, depth: int) -> None:
        for item in items:
            if isinstance(item, list):
                rec(item, depth + 1)
                continue
            try:
                out.append((depth, str(item.title).strip(), reader.get_destination_page_number(item)))
            except Exception:  # noqa: BLE001 - broken bookmarks are skipped
                continue

    try:
        rec(reader.outline, 1)
    except Exception:  # noqa: BLE001
        return []
    return [o for o in out if o[1]]


def parse_pdf(path: str | Path, title: str = "", use_outline: bool = True, summary_words: int = 40) -> DocumentTree:
    """Parse a PDF with pypdf (``pip install vectorless-rag[pdf]``).

    Uses the PDF bookmarks (outline) when the file has them, otherwise detects numbered
    headings such as ``2.3 Page Replacement`` in the page text.
    """
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise RuntimeError("PDF support needs pypdf: pip install 'vectorless-rag[pdf]'") from exc

    path = Path(path)
    reader = PdfReader(str(path))
    page_texts = [(i + 1, (pg.extract_text() or "")) for i, pg in enumerate(reader.pages)]
    meta_title = ""
    try:
        meta_title = (reader.metadata.title or "") if reader.metadata else ""
    except Exception:  # noqa: BLE001
        meta_title = ""
    title = title or meta_title or path.stem.replace("_", " ").replace("-", " ").title()

    outline = _pdf_outline(reader) if use_outline else []
    lines: list[Line] = []
    for number, text in page_texts:
        for line in text.splitlines():
            lines.append((number, line.rstrip()))

    if outline:
        marks: dict[int, list[tuple[int, str]]] = {}
        for depth, t, idx in outline:
            marks.setdefault(idx + 1, []).append((depth, t))
        titles = {t.lower() for _, t, _ in outline}
        merged: list[Line] = []
        for number, text in page_texts:
            for depth, t in marks.get(number, []):
                merged.append((number, "#" * min(depth, 6) + " " + t))
            for line in text.splitlines():
                if line.strip().lower() in titles:
                    continue  # the bookmark already produced this heading
                merged.append((number, line.rstrip()))
        return build_tree(merged, _md_heading, title=title, source=str(path), summary_words=summary_words)
    return build_tree(lines, _pdf_heading, title=title, source=str(path), summary_words=summary_words)


def parse_path(path: str | Path, **kwargs) -> DocumentTree:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        return parse_pdf(path, **kwargs)
    if path.suffix.lower() in {".md", ".markdown", ".txt"}:
        return parse_markdown(path.read_text(encoding="utf-8"), source=str(path), **kwargs)
    raise ValueError(f"Unsupported file type: {path.suffix} (use .md, .txt or .pdf)")
