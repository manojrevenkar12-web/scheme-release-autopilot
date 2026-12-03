"""The team glossary: which element a phrase in a rulebook names, per language.

Matching is longest-first and non-overlapping, so "Ultimate Debtor Name" is never read as "Debtor Name"."""

from __future__ import annotations

import re
from functools import cache

from .. import config


class Glossary:
    def __init__(self, terms: dict[str, dict[str, list[str]]]) -> None:
        self.by_lang: dict[str, list[tuple[str, str]]] = {}
        for lang, entries in terms.items():
            pairs = [(t, eid) for eid, ts in entries.items() for t in ts]
            pairs.sort(key=lambda p: -len(p[0]))
            self.by_lang[lang] = pairs

    def languages(self) -> set[str]:
        return set(self.by_lang)

    def find(self, text: str, lang: str) -> list[tuple[str, set[str]]]:
        """Each phrase found, with every element it can name (a phrase can name the same field in two messages)."""
        if lang not in self.by_lang:
            return []
        low = text.lower()
        taken = [False] * len(low)
        found: dict[str, set[str]] = {}
        for term, eid in self.by_lang[lang]:
            for m in re.finditer(re.escape(term.lower()), low):
                a, b = m.span()
                if a > 0 and low[a - 1].isalnum() or b < len(low) and low[b].isalnum():
                    continue
                if any(taken[a:b]) and term not in found:
                    continue
                for i in range(a, b):
                    taken[i] = True
                found.setdefault(term, set()).add(eid)
        return sorted(found.items())

    def names(self, text: str, lang: str, element_id: str) -> bool:
        return any(element_id in ids for _, ids in self.find(text, lang))


@cache
def default_glossary() -> Glossary:
    return Glossary(config.platform()["glossary"])
