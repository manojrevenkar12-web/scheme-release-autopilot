"""One change item through the autopilot: retrieve the clauses, draft criteria, verify them, and read the impact from
the code. The model reads; code decides what stands and which modules change."""

from __future__ import annotations

from dataclasses import dataclass

from .. import config
from ..domain import POSTAL_ADDRESS_PRESENT, Criterion, Element, ItemPlan, Rule
from .criteria import Verifier
from .glossary import Glossary, default_glossary
from .impact import CodeIndex
from .readers import DraftContext, Drafter
from .retrieval import ClauseIndex


@dataclass(frozen=True)
class ItemView:
    """What the platform is told about a change item: its id and change-log title. Never the answer."""

    id: str
    title: str
    lang: str
    version: str


class Autopilot:
    def __init__(self, catalog: dict[str, Element], index: CodeIndex, glossary: Glossary | None = None, verify: bool = True, version_filter: bool | None = None) -> None:
        cfg = config.platform()
        self.catalog = catalog
        self.index = index
        self.verifier = Verifier(catalog, glossary or default_glossary())
        self.verify = verify
        self.top_k = int(cfg["retrieval"]["top_k"])
        self.version_filter = bool(cfg["retrieval"]["filter_to_release_version"]) if version_filter is None else version_filter

    def plan(self, item: ItemView, clauses: ClauseIndex, drafter: Drafter) -> ItemPlan:
        hits = clauses.search(item.title, self.top_k, item.version if self.version_filter else None)
        retrieved = {h.clause.id: h.clause for h in hits}
        draft = drafter.draft(DraftContext(item.id, item.title, item.lang, item.version, [h.clause for h in hits]))
        plan = ItemPlan(item.id, retrieved=list(retrieved))
        if self.verify:
            v = self.verifier.verify(draft, retrieved, item.version, item.lang)
            plan.criteria, plan.unknown = v.criteria, v.reasons
        elif draft is not None:
            for d in draft.criteria:
                value = None if d.rule in ("mandatory", "not_allowed") else d.value
                plan.criteria.append(Criterion(Rule(d.element_id, d.rule, value, POSTAL_ADDRESS_PRESENT if d.conditional else None), d.clause_id, d.quote, "unverified"))
            if not draft.criteria:
                plan.unknown.append("no criteria drafted")
        else:
            plan.unknown.append("no criteria drafted")
        for c in plan.criteria:
            imp = self.index.impact(c.rule.element)
            plan.modules |= imp.certain
            plan.possible_modules |= imp.possible - imp.certain
        plan.possible_modules -= plan.modules
        return plan
