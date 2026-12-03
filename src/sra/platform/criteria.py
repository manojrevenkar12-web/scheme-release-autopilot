"""A drafted acceptance criterion stands only if code can prove it from the sentence it quotes.

The checks, in order (ADR 0002):
  1. the element exists in the message catalogue;
  2. the cited clause was retrieved and belongs to this release's version;
  3. the quote is in that clause, word for word;
  4. the quote names the element's message and the element (glossary, longest match);
  5. the quote carries the rule's marker, and the rule fits the element's kind;
  6. a value is in the quote; a change "from A to B" must take B; a code added must be new, a code removed must exist;
  7. a condition in the quote must be in the criterion, and the other way round;
  8. every element and every code the clause names is covered by some criterion.
Anything that fails is not guessed: the item goes to a person with the reasons."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .. import config
from ..domain import POSTAL_ADDRESS_PRESENT, Clause, CriteriaDraft, Criterion, CriterionDraft, Element, Rule
from .glossary import Glossary

_CODE = re.compile(r"\b[A-Z][A-Z0-9]{3,4}\b")
_KIND_OK = {
    "mandatory": {"text", "country", "uuid", "code", "bic", "amount"},
    "not_allowed": {"text", "country", "uuid", "code", "bic", "amount"},
    "max_length": {"text"},
    "max_amount": {"amount"},
    "code_add": {"code"},
    "code_remove": {"code"},
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _num(s: str) -> str:
    return re.sub(r"[.,](?=\d{3}\b)", "", s).rstrip(".,")


@dataclass
class Verified:
    criteria: list[Criterion] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


class Verifier:
    def __init__(self, catalog: dict[str, Element], glossary: Glossary, reading: dict[str, Any] | None = None) -> None:
        self.catalog = catalog
        self.glossary = glossary
        self.reading = reading if reading is not None else config.platform()["reading"]

    def check(self, d: CriterionDraft, clauses: dict[str, Clause], version: str, lang: str) -> str | None:
        """None if the drafted criterion is proven by its quote; otherwise the reason it is not."""
        el = self.catalog.get(d.element_id)
        if el is None:
            return f"{d.element_id}: not in the message catalogue"
        clause = clauses.get(d.clause_id)
        if clause is None:
            return f"{d.clause_id}: not among the retrieved clauses"
        if clause.version != version:
            return f"{d.clause_id}: version {clause.version}, release is {version}"
        quote = _norm(d.quote)
        if not quote or quote not in _norm(clause.text):
            return f"{d.clause_id}: quote is not in the clause"
        rd = self.reading.get(lang)
        if rd is None or lang not in self.glossary.languages():
            return f"{d.clause_id}: no reading rules or glossary for language '{lang}'"
        if el.message not in quote:
            return f"{d.element_id}: quote does not name {el.message}"
        if not self.glossary.names(quote, lang, el.id):
            return f"{d.element_id}: quote does not name this element"
        if el.kind not in _KIND_OK[d.rule]:
            return f"{d.element_id}: rule {d.rule} does not fit a {el.kind} element"
        low = quote.lower()
        if not any(m.lower() in low for m in rd["markers"][d.rule]):
            return f"{d.element_id}: quote has no marker for {d.rule}"
        if d.rule in ("max_length", "max_amount"):
            if d.value is None:
                return f"{d.element_id}: {d.rule} without a value"
            m = re.search(rd["from_to"], quote)
            if m:
                if _num(d.value) != _num(m.group(2)):
                    return f"{d.element_id}: value {d.value}, the clause changes it to {_num(m.group(2))}"
            elif _num(d.value) not in [_num(x) for x in re.findall(r"\d[\d.,]*", quote)]:
                return f"{d.element_id}: value {d.value} is not in the quote"
        if d.rule in ("code_add", "code_remove"):
            if not d.value or d.value not in _CODE.findall(quote):
                return f"{d.element_id}: code {d.value} is not in the quote"
            if d.rule == "code_add" and d.value in el.codes:
                return f"{d.element_id}: {d.value} is already allowed, it cannot be added"
            if d.rule == "code_remove" and d.value not in el.codes:
                return f"{d.element_id}: {d.value} is not allowed today, it cannot be removed"
        has_cond = any(re.search(rf"\b{re.escape(w)}\b", low) for w in rd["condition"])
        if has_cond != d.conditional:
            return f"{d.element_id}: condition {'missing from' if has_cond else 'not in'} the clause reading"
        return None

    def verify(self, draft: CriteriaDraft | None, clauses: dict[str, Clause], version: str, lang: str) -> Verified:
        out = Verified()
        if draft is None or not draft.criteria:
            out.reasons.append("no criteria drafted")
            return out
        seen: set[Rule] = set()
        cited: set[str] = set()
        for d in draft.criteria:
            why = self.check(d, clauses, version, lang)
            if why:
                out.reasons.append(why)
                continue
            rule = Rule(d.element_id, d.rule, None if d.rule in ("mandatory", "not_allowed") else _num(d.value or ""), POSTAL_ADDRESS_PRESENT if d.conditional else None)
            if rule in seen:
                continue
            seen.add(rule)
            cited.add(d.clause_id)
            out.criteria.append(Criterion(rule, d.clause_id, _norm(d.quote), "verified"))
        # coverage: everything the cited clauses name must be in some criterion
        for cid in sorted(cited):
            text = clauses[cid].text
            msgs = {m for m in self.catalog_messages() if m in text}
            for term, ids in self.glossary.find(text, lang):
                ids_here = {i for i in ids if i.split(":", 1)[0] in msgs}
                if ids_here and not any(c.rule.element in ids_here for c in out.criteria):
                    out.reasons.append(f"{cid}: '{term}' is named but no criterion covers it")
            for code in _CODE.findall(text):
                if any(code in self.catalog[e].codes or e in self._new_codes() and code in self._new_codes()[e] for e in self.catalog):
                    if not any(c.rule.value == code for c in out.criteria):
                        out.reasons.append(f"{cid}: code {code} is named but no criterion covers it")
        return out

    def catalog_messages(self) -> set[str]:
        return {e.message for e in self.catalog.values()}

    def _new_codes(self) -> dict[str, list[str]]:
        nc: dict[str, list[str]] = config.catalog().get("new_codes", {})
        return nc
