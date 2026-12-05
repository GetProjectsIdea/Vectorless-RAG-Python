"""Write tiny text-only PDFs for tests (no extra dependencies)."""

from __future__ import annotations

from pathlib import Path


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(
    path: Path, pages: list[list[str]], outline: list[tuple[str, int, int]] | None = None, title: str | None = None
) -> Path:
    """pages: lines per page. outline: (title, page index, depth 1|2) bookmarks in order."""
    objs: list[bytes] = []

    def add(body: str | bytes) -> int:
        objs.append(body.encode("latin-1") if isinstance(body, str) else body)
        return len(objs)

    catalog = add("")  # placeholder 1
    pages_obj = add("")  # placeholder 2
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for lines in pages:
        ops = ["BT", "/F1 11 Tf", "14 TL", "72 760 Td"]
        for line in lines:
            ops.append(f"({_esc(line)}) Tj T*")
        ops.append("ET")
        stream = "\n".join(ops).encode("latin-1")
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page_ids.append(
            add(
                f"<< /Type /Page /Parent {pages_obj} 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"
            )
        )
    kids = " ".join(f"{i} 0 R" for i in page_ids)
    objs[pages_obj - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()

    outline_ref = ""
    if outline:
        root_ol = add("")
        # Build a two-level tree: depth 1 items, each with optional depth 2 children.
        tops: list[tuple[int, list[int]]] = []
        item_ids: dict[int, int] = {}
        start = len(objs) + 1
        for n, (_, _, depth) in enumerate(outline):
            item_ids[n] = start + n
            if depth == 1:
                tops.append((n, []))
            else:
                tops[-1][1].append(n)
        parent_of: dict[int, int] = {}
        for t, kids_ in tops:
            parent_of[t] = root_ol
            for k in kids_:
                parent_of[k] = item_ids[t]
        siblings: list[list[int]] = [[t for t, _ in tops]] + [k for _, k in tops if k]
        prev_next: dict[int, tuple[int | None, int | None]] = {}
        for group in siblings:
            for i, n in enumerate(group):
                prev_next[n] = (group[i - 1] if i else None, group[i + 1] if i + 1 < len(group) else None)
        children = {t: k for t, k in tops}
        for n, (t, page, _) in enumerate(outline):
            parts = [f"/Title ({_esc(t)})", f"/Parent {parent_of[n]} 0 R", f"/Dest [{page_ids[page]} 0 R /Fit]"]
            p, nx = prev_next[n]
            if p is not None:
                parts.append(f"/Prev {item_ids[p]} 0 R")
            if nx is not None:
                parts.append(f"/Next {item_ids[nx]} 0 R")
            if children.get(n):
                ks = children[n]
                parts += [f"/First {item_ids[ks[0]]} 0 R", f"/Last {item_ids[ks[-1]]} 0 R", f"/Count {len(ks)}"]
            add("<< " + " ".join(parts) + " >>")
        objs[root_ol - 1] = (
            f"<< /Type /Outlines /First {item_ids[tops[0][0]]} 0 R "
            f"/Last {item_ids[tops[-1][0]]} 0 R /Count {len(outline)} >>"
        ).encode()
        outline_ref = f" /Outlines {root_ol} 0 R"
    objs[catalog - 1] = f"<< /Type /Catalog /Pages {pages_obj} 0 R{outline_ref} >>".encode()
    info = add(f"<< /Title ({_esc(title)}) >>") if title else None

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    trailer = f"<< /Size {len(objs) + 1} /Root {catalog} 0 R" + (f" /Info {info} 0 R" if info else "") + " >>"
    out += f"trailer\n{trailer}\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))
    return path
