"""BM25 over rulebook clauses. Small, dependency-free and good enough for one release's rulebook.

Tags such as <TwnNm> and message types such as pacs.008 are kept as tokens: they are the strongest signal a
change-log title shares with its clause."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from ..domain import Clause

_TOKEN = re.compile(r"<[A-Za-z]+>|[a-z]{4}\.\d{3}|[\w-]+", re.UNICODE)


def tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


@dataclass(frozen=True)
class Hit:
    clause: Clause
    score: float


class ClauseIndex:
    def __init__(self, clauses: list[Clause], k1: float = 1.4, b: float = 0.75) -> None:
        self.clauses = clauses
        self.k1, self.b = k1, b
        self.docs = [Counter(tokens(c.text)) for c in clauses]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lengths) / max(1, len(self.lengths))
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int, version: str | None = None) -> list[Hit]:
        q = tokens(query)
        hits: list[Hit] = []
        for c, d, length in zip(self.clauses, self.docs, self.lengths, strict=True):
            if version is not None and c.version != version:
                continue
            s = 0.0
            for t in q:
                f = d.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            if s > 0:
                hits.append(Hit(c, s))
        hits.sort(key=lambda h: (-h.score, h.clause.id))
        return hits[:k]
