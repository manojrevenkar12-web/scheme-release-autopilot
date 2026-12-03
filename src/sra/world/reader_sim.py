"""The language model and the people, simulated with stated error rates.

The simulated model drafts criteria from the clauses it was actually given: if retrieval missed the change clause, it
reads whatever came back. Its mistakes are the ones a reviewer sees in practice: an omitted rule, the old number of a
"from A to B" change, the previous version's clause, the same element in another message, the other party, a
dropped condition, swapped add/remove codes, an invented path, a reworded quote."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import cast

import numpy as np

from .. import config
from ..domain import ChangeItem, Clause, CriteriaDraft, CriterionDraft, Rule, RuleKind
from ..platform.readers import DraftContext
from ..rng import chance, keyed
from .codebase import Codebase
from .rulebook import ClauseTruth


def other_party(element: str) -> str:
    if "/Dbtr/" in element:
        return element.replace("/Dbtr/", "/Cdtr/")
    if "/Cdtr/" in element:
        return element.replace("/Cdtr/", "/Dbtr/")
    if element.endswith("Dbtr/Nm"):
        return element.replace("Dbtr/Nm", "UltmtDbtr/Nm")
    return element


def old_value(text: str, new: str | None) -> str | None:
    """The number a change moves away from: A in "from A to B" (de A a B, de A para B)."""
    m = re.search(r"\b(?:from|de|passa de) (\d+) (?:to|a|para) (\d+)", text)
    return m.group(1) if m else None


def swap_codes(rules: tuple[Rule, ...]) -> tuple[Rule, ...]:
    add = [r for r in rules if r.kind == "code_add"]
    rem = [r for r in rules if r.kind == "code_remove"]
    if not add or not rem:
        return rules
    return (Rule(add[0].element, "code_add", rem[0].value), Rule(rem[0].element, "code_remove", add[0].value))


@dataclass
class SimulatedDrafter:
    seed: int
    items: dict[str, ChangeItem]
    clause_truth: dict[str, ClauseTruth]

    def draft(self, ctx: DraftContext) -> CriteriaDraft | None:
        m = config.world()["model"]
        item = self.items[ctx.item_id]
        got = {c.id: c for c in ctx.retrieved}
        if item.clause_id not in got:
            for c in ctx.retrieved:  # reads the best-ranked clause that states anything
                t = self.clause_truth[c.id]
                if t.rules:
                    return CriteriaDraft(criteria=[CriterionDraft(element_id=r.element, rule=cast(RuleKind, r.kind), value=r.value, conditional=False, clause_id=c.id, quote=c.text) for r in t.rules])
            return CriteriaDraft(criteria=[])
        clause = got[item.clause_id]
        rules = item.rules
        if chance(self.seed, "model", item.id, "verb_swap") < m["verb_swap"]:
            rules = swap_codes(rules)
        out: list[CriterionDraft] = []
        for i, r in enumerate(rules):

            def p(name: str, i: int = i) -> float:
                return chance(self.seed, "model", item.id, i, name)

            if p("omit") < m["omit"]:
                continue
            cid, quote, element, value = clause.id, clause.text, r.element, r.value
            conditional = r.condition is not None
            prev = self._near(ctx.retrieved, r.element, "previous")
            twin = self._near(ctx.retrieved, r.element, "other_message")
            if prev is not None and p("previous_version") < m["previous_version"]:
                cid, quote = prev.id, prev.text
                tr = self.clause_truth[prev.id].rules
                value = tr[0].value if tr else value
            elif twin is not None and p("other_message") < m["other_message"]:
                tr = self.clause_truth[twin.id].rules
                cid, quote = twin.id, twin.text
                element = tr[0].element if tr else element
                value = tr[0].value if tr else value
            if r.kind in ("max_length", "max_amount") and p("old_value") < m["old_value"]:
                value = old_value(clause.text, r.value) or value
            if p("wrong_element") < m["wrong_element"]:
                element = other_party(element)
            if conditional and p("drop_condition") < m["drop_condition"]:
                conditional = False
            if p("invented_element") < m["invented_element"]:
                element = element + "Strd"
            if p("loose_quote") < m["loose_quote"]:
                quote = "As amended, " + quote[0].lower() + quote[1:]
            out.append(CriterionDraft(element_id=element, rule=cast(RuleKind, r.kind), value=value, conditional=conditional, clause_id=cid, quote=quote))
        return CriteriaDraft(criteria=out)

    def _near(self, retrieved: list[Clause], element: str, role: str) -> Clause | None:
        path = element.split(":", 1)[1]
        for c in retrieved:
            if c.role == role and self.clause_truth[c.id].element.split(":", 1)[1] == path:
                return c
        return None


def model_impact(seed: int, who: str, item_id: str, element: str, codebase: Codebase, rates: dict[str, float]) -> set[str]:
    """Which modules a model (or a person) names as impacted: direct readers more often than library users."""
    out: set[str] = set()
    for module in sorted(codebase.reads):
        if not codebase.depends(module, element):
            continue
        direct = element in codebase.reads[module]
        p = rates["impact_direct"] if direct else rates["impact_through_library"]
        if chance(seed, "impact", who, item_id, element, module) < p:
            out.add(module)
    rng: np.random.Generator = keyed(seed, "spurious", who, item_id, element)
    k = int(rng.poisson(rates["spurious_modules"]))
    others = sorted(m for m in codebase.reads if not codebase.depends(m, element))
    if k and others:
        out |= {str(x) for x in rng.choice(others, size=min(k, len(others)), replace=False)}
    return out


def person_reads(seed: int, item_id: str, rules: tuple[Rule, ...], clause_text: str, who: str = "analyst") -> list[Rule]:
    """An analyst writing criteria by hand, with the manual error rates."""
    m = config.world()["people"]["manual"]
    if chance(seed, who, item_id, "verb_swap") < m["verb_swap"]:
        rules = swap_codes(rules)
    out: list[Rule] = []
    for i, r in enumerate(rules):

        def p(name: str, i: int = i) -> float:
            return chance(seed, who, item_id, i, name)

        if p("omit") < m["omit"]:
            continue
        value, element, cond = r.value, r.element, r.condition
        if r.kind in ("max_length", "max_amount") and p("wrong_value") < m["wrong_value"]:
            value = old_value(clause_text, r.value) or value
        if p("wrong_element") < m["wrong_element"]:
            element = other_party(element)
        if cond and p("drop_condition") < m["drop_condition"]:
            cond = None
        out.append(Rule(element, r.kind, value, cond))
    return out
