"""The desk behind the API and the MCP server: one season's releases, the code index, and the autopilot.

The demo runs on a simulated world (seed 11) with the simulated reader. Swap `drafter` for an LLMDrafter around a real
reader, and the release clauses and repository files for real ones, and nothing else changes."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache
from typing import Any

from ..domain import Criterion, ItemPlan, Release
from ..platform.impact import CodeIndex
from ..platform.pipeline import Autopilot, ItemView
from ..platform.readers import Drafter
from ..platform.readiness import Change, ChangeRecord, QualityGate, Readiness, Story, TestRun, evaluate
from ..platform.retrieval import ClauseIndex
from ..platform.stories import StoryDraft, render
from ..platform.testgen import RuleEngine, scenarios, to_xml
from ..world.reader_sim import SimulatedDrafter
from ..world.world import World, build_world


@dataclass
class Desk:
    world: World
    drafter: Drafter
    index: CodeIndex
    autopilot: Autopilot
    plans: dict[str, ItemPlan] = field(default_factory=dict)

    def release(self, scheme: str) -> Release:
        for r in self.world.releases:
            if r.scheme == scheme:
                return r
        raise KeyError(scheme)

    def releases(self) -> list[dict[str, Any]]:
        return [{"scheme": r.scheme, "name": r.name, "version": r.version, "lang": r.lang, "items": len(r.items)} for r in self.world.releases]

    def plan_release(self, scheme: str) -> dict[str, ItemPlan]:
        rel = self.release(scheme)
        cidx = ClauseIndex(list(rel.clauses.values()))
        for i in rel.items:
            if i.id not in self.plans:
                self.plans[i.id] = self.autopilot.plan(ItemView(i.id, i.title, i.lang, rel.version), cidx, self.drafter)
        return {i.id: self.plans[i.id] for i in rel.items}

    def story(self, scheme: str, item_id: str) -> StoryDraft:
        plans = self.plan_release(scheme)
        rel = self.release(scheme)
        item = next(i for i in rel.items if i.id == item_id)
        crit: list[Criterion] = [c for p in plans.values() for c in p.criteria]
        return render(plans[item_id], item.title, scheme, self.world.catalog, crit)

    def test_messages(self, scheme: str, item_id: str) -> list[dict[str, str]]:
        plans = self.plan_release(scheme)
        engine = RuleEngine(self.world.catalog, [c.rule for p in plans.values() for c in p.criteria])
        out = []
        for c in plans[item_id].criteria:
            msg = self.world.catalog[c.rule.element].message
            for s in scenarios(c, engine):
                out.append({"scenario": s.id, "title": s.title, "expect": s.expect, "xml": to_xml(msg, s.values)})
        return out

    def readiness(self, scheme: str, unmerged: set[tuple[str, str]] | None = None) -> Readiness:
        plans = self.plan_release(scheme)
        rel = self.release(scheme)
        stories = [Story(f"PAY-{100 + n}", i.id, i.title) for n, i in enumerate(rel.items)]
        pairs = [(i, m) for i, p in plans.items() for m in sorted(p.modules | p.possible_modules)]
        changes = [Change(i, m, f"{n:07x}", (i, m) not in (unmerged or set())) for n, (i, m) in enumerate(pairs)]
        runs = [TestRun(i, m, "generated", True) for i, m in pairs]
        gates = [QualityGate(m, True) for m in self.world.codebase.reads]
        return evaluate(plans, stories, changes, runs, gates, ChangeRecord("CHG0031870", True), {i.id: i.title for i in rel.items})


@cache
def demo_desk(seed: int = 11) -> Desk:
    world = build_world(seed, "dev")
    index = CodeIndex(world.codebase.files, list(world.catalog))
    items = {i.id: i for r in world.releases for i in r.items}
    return Desk(world, SimulatedDrafter(seed, items, world.clause_truth), index, Autopilot(world.catalog, index))
