"""LLM-guided tree search: read the table of contents, open the right section, answer with citations."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from .llm import LLM
from .text import count_words
from .tree import DocumentTree, Node

CHOOSE_PROMPT = """You are helping a student find the answer to a question in their study notes.
You see a table of contents. Pick the section(s) most likely to contain the answer.
TASK: choose_sections
DOCUMENT: {doc}
CURRENT SECTION: {current}
QUESTION: {question}
MAX_SELECT: {max_select}
{history}
CANDIDATES:
{candidates}

INSTRUCTIONS: Think about which topic the question belongs to, even if it uses different words.
Reply with JSON only, in this form: {{"selected": [up to {max_select} candidate ids as strings], "reason": "one short sentence"}}.
Only use ids from the CANDIDATES list ({valid}). Use [] if none of them can contain the answer."""

ANSWER_PROMPT = """You are a helpful tutor. Answer the student's question using ONLY the notes below.
TASK: answer
QUESTION: {question}
CONTEXT:
{context}
INSTRUCTIONS: Reply with JSON only: {{"answer": "2-4 sentence answer", "sources": ["section ids you used"]}}.
If the notes do not contain the answer, say so in the answer and return an empty sources list."""


@dataclass
class Step:
    node_id: str
    title: str
    candidates: list[str]
    selected: list[str]
    reason: str
    fallback: bool = False


@dataclass
class Retrieval:
    question: str
    nodes: list[Node]
    steps: list[Step] = field(default_factory=list)
    llm_calls: int = 0
    seconds: float = 0.0

    @property
    def context_words(self) -> int:
        return sum(count_words(n.full_text()) for n in self.nodes)

    def citations(self) -> list[str]:
        return [f"[{n.node_id}] {n.title} ({n.pages})" for n in self.nodes]


@dataclass
class Answer:
    question: str
    text: str
    sources: list[str]
    retrieval: Retrieval

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.text,
            "sources": self.sources,
            "citations": self.retrieval.citations(),
            "path": [{"at": s.title, "selected": s.selected, "reason": s.reason} for s in self.retrieval.steps],
            "llm_calls": self.retrieval.llm_calls,
            "context_words": self.retrieval.context_words,
        }


def parse_json_reply(text: str) -> dict:
    """Extract the first JSON object from a model reply (tolerates code fences and chatter)."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {"selected": value} if isinstance(value, list) else {}
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        value = json.loads(text[start : i + 1])
                        if isinstance(value, dict):
                            return value
                    except json.JSONDecodeError:
                        break
                    break
        start = text.find("{", start + 1)
    return {}


def selected_ids(
    reply: str, valid: list[str], max_select: int, titles: dict[str, str] | None = None
) -> tuple[list[str], str]:
    """Valid candidate ids chosen by the model, in order, de-duplicated.

    Small models sometimes answer with a deeper id ("2.3" when the candidates are "1".."5")
    or with a section title instead of an id; both are mapped back to a candidate.
    """
    data = parse_json_reply(reply)
    raw = data.get("selected", data.get("ids", data.get("node_ids", [])))
    if isinstance(raw, (str, int, float)):
        raw = [raw]
    ids = [str(x).strip().strip("[]") for x in raw] if isinstance(raw, list) else []
    if not data:
        ids = re.findall(r"\b\d+(?:\.\d+)*\b", reply)  # last resort: ids mentioned in prose
    seen: list[str] = []
    by_title = {t.strip().lower(): i for i, t in (titles or {}).items()}
    for i in ids:
        if i not in valid:
            i = by_title.get(i.lower(), i)
        if i not in valid:
            i = next((v for v in valid if i.startswith(v + ".")), i)  # descendant -> its candidate
        if i in valid and i not in seen:
            seen.append(i)
    return seen[:max_select], str(data.get("reason", "")).strip()


class TreeNavigator:
    """Walks a DocumentTree top-down, asking the LLM which child sections to open."""

    def __init__(
        self,
        tree: DocumentTree,
        llm: LLM,
        max_select: int = 2,
        max_calls: int = 12,
        max_results: int = 3,
        summary_chars: int = 320,
        max_context_words: int = 1500,
    ):
        self.tree = tree
        self.llm = llm
        self.max_select = max_select
        self.max_calls = max_calls
        self.max_results = max_results
        self.summary_chars = summary_chars
        self.max_context_words = max_context_words

    # ------------------------------------------------------------------ prompts
    def _candidates(self, node: Node) -> str:
        rows = []
        for c in node.children:
            summ = c.summary if len(c.summary) <= self.summary_chars else c.summary[: self.summary_chars - 3] + "..."
            sub = ", ".join(g.title for g in c.children[:6])
            rows.append(f"[{c.node_id}] {c.title} ({c.pages})")
            rows.append(f"    summary: {summ}" + (f" Subsections: {sub}." if sub else ""))
        return "\n".join(rows)

    def choose_prompt(self, question: str, node: Node, history: list[str] | None = None) -> str:
        hist = ""
        if history:
            hist = "EARLIER QUESTIONS: " + " | ".join(history[-3:])
        current = "table of contents (top level)" if node is self.tree.root else f"[{node.node_id}] {node.title}"
        return CHOOSE_PROMPT.format(
            doc=self.tree.title,
            current=current,
            question=question,
            max_select=self.max_select,
            history=hist,
            candidates=self._candidates(node),
            valid=", ".join(c.node_id for c in node.children),
        )

    # ------------------------------------------------------------------ search
    def retrieve(self, question: str, history: list[str] | None = None) -> Retrieval:
        t0 = time.perf_counter()
        result = Retrieval(question=question, nodes=[])
        self._visit(self.tree.root, question, history, result)
        if not result.nodes and self.tree.root.text.strip():
            result.nodes.append(self.tree.root)
        result.seconds = time.perf_counter() - t0
        return result

    def _visit(self, node: Node, question: str, history: list[str] | None, result: Retrieval) -> None:
        if len(result.nodes) >= self.max_results:
            return
        if node.is_leaf:
            if node not in result.nodes:
                result.nodes.append(node)
            return
        if result.llm_calls >= self.max_calls:
            # Out of budget: keep the whole subtree as context rather than guessing deeper.
            if node is not self.tree.root and node not in result.nodes:
                result.nodes.append(node)
            return
        valid = [c.node_id for c in node.children]
        reply = self.llm.complete(self.choose_prompt(question, node, history), json_mode=True)
        result.llm_calls += 1
        ids, reason = selected_ids(reply, valid, self.max_select, {c.node_id: c.title for c in node.children})
        result.steps.append(Step(node.node_id, node.title, valid, ids, reason))
        if not ids:
            if node is not self.tree.root and node.text.strip() and node not in result.nodes:
                result.nodes.append(node)  # the parent's own text is the best we have
            return
        for cid in ids:
            child = next(c for c in node.children if c.node_id == cid)
            self._visit(child, question, history, result)

    # ------------------------------------------------------------------ answer
    def context(self, nodes: list[Node]) -> str:
        parts, used = [], 0
        for n in nodes:
            body = n.full_text().split()
            take = body[: max(0, self.max_context_words - used)]
            if not take:
                break
            used += len(take)
            parts.append(f"### [{n.node_id}] {n.title} ({n.pages})\n" + " ".join(take))
        return "\n\n".join(parts)

    def answer(self, question: str, history: list[str] | None = None) -> Answer:
        retrieval = self.retrieve(question, history)
        if not retrieval.nodes:
            return Answer(question, "I could not find a relevant section in these notes.", [], retrieval)
        prompt = ANSWER_PROMPT.format(question=question, context=self.context(retrieval.nodes))
        reply = self.llm.complete(prompt, json_mode=True)
        retrieval.llm_calls += 1
        data = parse_json_reply(reply)
        text = str(data.get("answer") or reply).strip()
        valid = {n.node_id for n in retrieval.nodes}
        sources = (
            [str(s) for s in data.get("sources", []) if str(s) in valid]
            if isinstance(data.get("sources"), list)
            else []
        )
        if not sources and data.get("sources") is None:
            sources = [n.node_id for n in retrieval.nodes]
        return Answer(question, text, sources, retrieval)
