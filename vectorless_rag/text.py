"""Small, dependency-free text helpers shared by the tree builder, the mock LLM and BM25."""

from __future__ import annotations

import re
from collections import Counter

STOPWORDS = frozenset(
    """a about above after again against all also am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has have having
    he her here hers him his how i if in into is it its itself just me more most my no nor not now of off on
    once only or other our ours out over own same she should so some such than that the their theirs them then
    there these they this those through to too under until up very was we were what when where which while who
    whom why will with would you your yours explain define describe give tell list mean means meaning use used
    using does way ways one two three many much called name named kind example examples""".split()
)

_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")


def stem(word: str) -> str:
    """A tiny suffix stripper (good enough for matching 'scheduling' with 'schedule')."""
    w = word.lower().replace("'", "")
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ied", "ness", "ment", "ers", "er", "es", "ed", "ly", "s"):
        if len(w) - len(suffix) >= 3 and w.endswith(suffix):
            w = w[: -len(suffix)]
            if suffix in ("ies", "ied"):
                w += "y"
            break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
        w = w[:-1]
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]
    return w


def words(text: str) -> list[str]:
    """Lower-case word tokens (no stemming, stopwords kept)."""
    return _WORD.findall(text.lower())


def tokenize(text: str) -> list[str]:
    """Stemmed tokens without stopwords, used for scoring."""
    return [stem(w) for w in words(text) if w not in STOPWORDS and len(w) > 1]


def sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])", text)
    return [p.strip() for p in parts if p.strip()]


def strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\|", "", text, flags=re.M)
    text = text.replace("|", " ")
    text = re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", text)
    return text


def keywords(text: str, k: int = 6) -> list[str]:
    """Most frequent non-stopword words (original surface form of the first occurrence)."""
    counts: Counter[str] = Counter()
    surface: dict[str, str] = {}
    for w in words(strip_markdown(text)):
        if w in STOPWORDS or len(w) < 3 or w.isdigit():
            continue
        s = stem(w)
        counts[s] += 1
        surface.setdefault(s, w)
    return [surface[s] for s, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def summarize(text: str, max_words: int = 40) -> str:
    """Deterministic extractive summary: first sentence(s) up to max_words plus a keyword hint."""
    clean = strip_markdown(text)
    out: list[str] = []
    count = 0
    for s in sentences(clean):
        n = len(s.split())
        if out and count + n > max_words:
            break
        out.append(s)
        count += n
        if count >= max_words * 0.6:
            break
    summary = " ".join(out)
    if len(summary.split()) > max_words:
        summary = " ".join(summary.split()[:max_words]) + " ..."
    kw = keywords(text)
    if kw:
        summary = (summary + " " if summary else "") + "Keywords: " + ", ".join(kw) + "."
    return summary


def count_words(text: str) -> int:
    return len(text.split())
