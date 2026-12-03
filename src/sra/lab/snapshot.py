"""A sample release as the console shows it: each change item with its source sentence, verified criteria, impacted
modules, Gherkin, generated scenarios and test message, and the release's evidence pack. Generated, never edited."""

from __future__ import annotations

import hashlib
from typing import Any

from ..domain import Criterion
from ..platform.impact import CodeIndex
from ..platform.pipeline import Autopilot, ItemView
from ..platform.readiness import Change, ChangeRecord, QualityGate, Story, TestRun, evaluate
from ..platform.retrieval import ClauseIndex
from ..platform.stories import render
from ..platform.testgen import RuleEngine, to_xml
from ..sim.deliver import run_design
from ..world.reader_sim import SimulatedDrafter
from ..world.world import build_world


def sample(seed: int = 11, split: str = "dev") -> dict[str, Any]:
    world = build_world(seed, split)
    index = CodeIndex(world.codebase.files, list(world.catalog))
    items = {i.id: i for r in world.releases for i in r.items}
    drafter = SimulatedDrafter(seed, items, world.clause_truth)
    ap = Autopilot(world.catalog, index)
    outcomes = {o.item_id: o for o in run_design(world, "autopilot", index)}
    manual = {o.item_id: o for o in run_design(world, "manual", index)}
    releases = []
    for rel in world.releases:
        cidx = ClauseIndex(list(rel.clauses.values()))
        plans = {i.id: ap.plan(ItemView(i.id, i.title, i.lang, rel.version), cidx, drafter) for i in rel.items}
        all_criteria: list[Criterion] = [c for p in plans.values() for c in p.criteria]
        engine = RuleEngine(world.catalog, [c.rule for c in all_criteria])
        out_items = []
        for n, item in enumerate(rel.items):
            plan = plans[item.id]
            story = render(plan, item.title, rel.scheme, world.catalog, all_criteria)
            first = story.scenarios[0] if story.scenarios else None
            el = world.catalog.get(plan.criteria[0].rule.element) if plan.criteria else None
            out_items.append(
                {
                    "id": item.id,
                    "key": f"PAY-{100 + n}",
                    "title": item.title,
                    "clause": {"id": item.clause_id, "text": rel.clauses[item.clause_id].text},
                    "criteria": [
                        {
                            "rule": c.rule.kind,
                            "element": c.rule.element,
                            "value": c.rule.value,
                            "conditional": bool(c.rule.condition),
                            "clause": c.clause_id,
                            "quote": c.quote,
                        }
                        for c in plan.criteria
                    ],
                    "needs_person": plan.unknown,
                    "modules": sorted(plan.modules),
                    "possible_modules": sorted(plan.possible_modules),
                    "gherkin": story.gherkin,
                    "scenarios": [{"kind": s.kind, "title": s.title, "expect": s.expect} for s in story.scenarios],
                    "test_message": to_xml(el.message, first.values) if (first and el) else None,
                    "test_message_expect": first.expect if first else None,
                    "engine_errors": engine.check(el.message, first.values) if (first and el) else [],
                    "hours": {"autopilot": round(outcomes[item.id].hours, 2), "manual": round(manual[item.id].hours, 2)},
                    "ready_day": {"autopilot": outcomes[item.id].ready_day, "manual": manual[item.id].ready_day},
                    "escaped": {"autopilot": outcomes[item.id].escaped, "manual": manual[item.id].escaped},
                }
            )
        stories = [Story(f"PAY-{100 + n}", i.id, i.title) for n, i in enumerate(rel.items)]
        changes = [Change(i, m, hashlib.blake2b(f"{i}{m}".encode(), digest_size=4).hexdigest(), True) for i, p in plans.items() for m in sorted(p.modules | p.possible_modules)]
        runs = [TestRun(i, m, "generated", True) for i, p in plans.items() for m in sorted(p.modules | p.possible_modules)]
        # one module left unmerged and one quality gate red, so the pack shows what a hold looks like
        if changes:
            changes[0] = Change(changes[0].item_id, changes[0].module, changes[0].commit, False)
        gates = [QualityGate(m, m != "fees") for m in world.codebase.reads]
        verdict = evaluate(plans, stories, changes, runs, gates, ChangeRecord("CHG0031870", True), {i.id: i.title for i in rel.items})
        releases.append(
            {
                "scheme": rel.scheme,
                "name": rel.name,
                "version": rel.version,
                "lang": rel.lang,
                "window_days": rel.window_days,
                "items": out_items,
                "readiness": {
                    "ready": verdict.ready,
                    "reasons": verdict.reasons,
                    "gaps": [{"item": g.item_id, "module": g.module, "missing": g.missing} for g in verdict.gaps][:12],
                    "traced_rows": len(verdict.traced),
                    "notes": verdict.notes[:8],
                },
            }
        )
    return {"seed": seed, "split": split, "releases": releases}
