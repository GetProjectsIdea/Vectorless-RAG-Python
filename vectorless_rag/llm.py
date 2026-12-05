"""Pluggable LLM backends.

* ``OllamaLLM`` calls a local Ollama server (no API key, no cloud).
* ``MockLLM`` is deterministic and offline. It reads the same prompts and answers with
  simple term-overlap reasoning, so the whole pipeline can be tested in CI.
* ``ScriptedLLM`` replays canned replies, handy for unit tests.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from typing import Protocol, runtime_checkable

from .text import sentences, tokenize


@runtime_checkable
class LLM(Protocol):
    name: str

    def complete(self, prompt: str, json_mode: bool = False) -> str: ...


class LLMError(RuntimeError):
    pass


# --------------------------------------------------------------------------- Ollama
class OllamaLLM:
    """Minimal client for Ollama's ``/api/generate`` endpoint (standard library only)."""

    def __init__(
        self,
        model: str = "qwen2.5:1.5b",
        host: str | None = None,
        timeout: float = 120.0,
        temperature: float = 0.0,
        num_ctx: int = 8192,
    ):
        self.model = model
        self.host = (host or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
        if not self.host.startswith(("http://", "https://")):
            self.host = "http://" + self.host
        self.timeout = timeout
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.name = f"ollama:{model}"

    def payload(self, prompt: str, json_mode: bool = False) -> dict:
        body = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": self.temperature, "num_ctx": self.num_ctx},
        }
        if json_mode:
            body["format"] = "json"
        return body

    def complete(self, prompt: str, json_mode: bool = False) -> str:
        data = json.dumps(self.payload(prompt, json_mode)).encode()
        req = urllib.request.Request(
            self.host + "/api/generate", data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                reply = json.loads(resp.read().decode())
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"Cannot reach Ollama at {self.host} ({exc}). Is `ollama serve` running?") from exc
        if "error" in reply:
            raise LLMError(f"Ollama error: {reply['error']}")
        return str(reply.get("response", ""))


# --------------------------------------------------------------------------- Mock
CANDIDATE = re.compile(r"^\[(?P<id>[0-9.]+)\]\s+(?P<title>.+?)\s+\((?P<pages>pp?\.\s*[0-9-]+)\)\s*$")


def _field(prompt: str, name: str) -> str:
    m = re.search(rf"^{name}:\s*(.*)$", prompt, re.M)
    return m.group(1).strip() if m else ""


class MockLLM:
    """A deterministic stand-in for a real model.

    ``choose`` prompts: score each candidate by IDF-weighted overlap between the question
    and the candidate title (x3) and summary (x1), pick the best (and a close runner-up).
    ``answer`` prompts: return the context sentences that overlap the question most.
    """

    name = "mock"

    def __init__(self, runner_up_ratio: float = 0.85):
        self.runner_up_ratio = runner_up_ratio
        self.calls = 0

    def complete(self, prompt: str, json_mode: bool = False) -> str:
        self.calls += 1
        task = _field(prompt, "TASK")
        if task == "choose_sections":
            return json.dumps(self._choose(prompt))
        if task == "answer":
            return json.dumps(self._answer(prompt))
        return json.dumps({"error": "unknown task"})

    @staticmethod
    def _parse_candidates(prompt: str) -> list[dict]:
        cands: list[dict] = []
        for line in prompt.splitlines():
            m = CANDIDATE.match(line.strip())
            if m:
                cands.append({"id": m.group("id"), "title": m.group("title"), "summary": ""})
            elif cands and line.strip().lower().startswith("summary:"):
                cands[-1]["summary"] = line.split(":", 1)[1].strip()
        return cands

    def _choose(self, prompt: str) -> dict:
        q = set(tokenize(_field(prompt, "QUESTION")))
        max_select = int(_field(prompt, "MAX_SELECT") or 2)
        cands = self._parse_candidates(prompt)
        if not cands or not q:
            return {"selected": [], "reason": "nothing to compare"}
        docs = [(set(tokenize(c["title"])), set(tokenize(c["summary"]))) for c in cands]
        n = len(cands)

        def idf(t: str) -> float:
            df = sum(1 for title, summ in docs if t in title or t in summ)
            return math.log(1 + (n + 1) / (df + 0.5))

        scored = []
        for c, (title, summ) in zip(cands, docs, strict=True):
            s = sum(idf(t) * (3.0 * (t in title) + 1.0 * (t in summ)) for t in q)
            scored.append((s, c["id"], c["title"]))
        scored.sort(key=lambda x: (-x[0], x[1]))
        best = scored[0][0]
        if best <= 0:
            return {"selected": [], "reason": "no candidate shares terms with the question"}
        picked = [scored[0]]
        for s, cid, t in scored[1:max_select]:
            if s >= best * self.runner_up_ratio:
                picked.append((s, cid, t))
        reason = "; ".join(f"'{t}' matches the question (score {s:.1f})" for s, _, t in picked)
        return {"selected": [cid for _, cid, _ in picked], "reason": reason}

    def _answer(self, prompt: str) -> dict:
        q = set(tokenize(_field(prompt, "QUESTION")))
        context = prompt.split("CONTEXT:", 1)[-1].split("INSTRUCTIONS:", 1)[0]
        blocks = re.split(r"^### \[([0-9.]+)\] .*$", context, flags=re.M)
        scored = []
        order = 0
        for i in range(1, len(blocks) - 1, 2):
            nid, body = blocks[i], blocks[i + 1]
            for s in sentences(body):
                overlap = len(q & set(tokenize(s)))
                scored.append((overlap, -order, s, nid))
                order += 1
        scored.sort(reverse=True)
        best = [x for x in scored[:2] if x[0] > 0]
        if not best:
            return {"answer": "I could not find this in the notes.", "sources": []}
        best.sort(key=lambda x: -x[1])
        return {"answer": " ".join(s for _, _, s, _ in best), "sources": sorted({nid for *_, nid in best})}


# --------------------------------------------------------------------------- Scripted
class ScriptedLLM:
    """Returns pre-written replies in order and records every prompt."""

    name = "scripted"

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.prompts: list[str] = []

    def complete(self, prompt: str, json_mode: bool = False) -> str:
        self.prompts.append(prompt)
        if not self.replies:
            raise LLMError("ScriptedLLM ran out of replies")
        return self.replies.pop(0)


def get_llm(name: str = "mock", model: str | None = None, host: str | None = None, timeout: float = 120.0) -> LLM:
    name = name.lower()
    if name == "mock":
        return MockLLM()
    if name == "ollama":
        return OllamaLLM(model=model or os.environ.get("VRAG_MODEL", "qwen2.5:1.5b"), host=host, timeout=timeout)
    raise ValueError(f"Unknown LLM backend: {name!r} (use 'mock' or 'ollama')")
