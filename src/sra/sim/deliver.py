"""A season of scheme releases delivered by one design, on one world, scored against the truth.

For every rule a change item really makes, and every module that really depends on its element:
  - the module is not in the plan, or the criterion is missing or wrong: the defect is built in, and only the
    regression suite can catch it;
  - otherwise the team may forget the module (a trace gate or a checklist can catch that), or write a bug of the
    kind one scenario would catch (positive, negative or boundary), which the test plan catches if it has that scenario.
Draws are keyed by seed, item, rule and module, so every design meets the same bugs and the same regression luck."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Any

from .. import config
from ..domain import ItemPlan, Rule
from ..platform.impact import CodeIndex
from ..platform.pipeline import Autopilot, ItemView
from ..platform.readiness import Change, ChangeRecord, QualityGate, Story, TestRun, evaluate
from ..platform.retrieval import ClauseIndex
from ..rng import chance
from ..world.reader_sim import SimulatedDrafter, model_impact, person_reads
from ..world.world import World


@dataclass
class ItemOutcome:
    item_id: str
    scheme: str
    shape: str
    truth: int
    final: list[Rule]
    person_rules: int
    verified_rules: int
    hours: float
    modules: int
    possible: int
    spurious: int
    missed_modules: int
    defects: int = 0
    escaped: int = 0
    traced: int = 0
    pairs: int = 0
    trace_gaps: int = 0
    late: bool = False
    ready_day: int = 0
    false_note: bool = False
    unknown: list[str] = field(default_factory=list)


def _scenario_kinds(kind: str) -> list[str]:
    kinds: list[str] = config.platform()["scenarios"][kind]
    return kinds


def run_design(world: World, design: str, index: CodeIndex | None = None) -> list[ItemOutcome]:
    spec = config.designs()["designs"][design]
    w = config.world()
    people = w["people"]
    model_rates = {k: float(v) for k, v in w["model"].items()}
    manual_rates = {k: float(v) for k, v in people["manual"].items()}
    dev = people["development"]
    seed = world.seed
    cat = world.catalog
    index = index or CodeIndex(world.codebase.files, list(cat))
    items = {i.id: i for r in world.releases for i in r.items}
    drafter = SimulatedDrafter(seed, items, world.clause_truth)
    analysis, impact_by, tests_by, gate = spec["analysis"], spec["impact"], spec["tests"], bool(spec["trace_gate"])
    if analysis == "verified":
        autopilot: Autopilot | None = Autopilot(cat, index, verify=True)
    elif analysis == "model_unverified":
        autopilot = Autopilot(cat, index, verify=False)
    elif analysis == "model_reviewed":
        autopilot = Autopilot(cat, index, verify=False, version_filter=False)
    else:
        autopilot = None
    family = "autopilot" if gate or tests_by == "generated" else ("copilot" if analysis == "model_reviewed" else "manual")
    outcomes: list[ItemOutcome] = []

    for release in world.releases:
        cidx = ClauseIndex(list(release.clauses.values()))
        rel_out: list[ItemOutcome] = []
        plans: dict[str, ItemPlan] = {}
        forgot: dict[tuple[str, str], bool] = {}
        for item in release.items:
            truth = list(item.rules)
            clause_text = release.clauses[item.clause_id].text
            hours = 0.0
            person: list[Rule] = []
            verified: list[Rule] = []
            unknown: list[str] = []
            if autopilot is None:
                person = person_reads(seed, item.id, item.rules, clause_text)
                hours += manual_rates["analysis_hours_per_item"] + manual_rates["analysis_hours_per_criterion"] * len(truth)
                final = list(person)
            else:
                plan = autopilot.plan(ItemView(item.id, item.title, item.lang, release.version), cidx, drafter)
                drafted = [c.rule for c in plan.criteria]
                unknown = list(plan.unknown)
                if analysis == "model_reviewed":
                    hours += people["copilot"]["review_hours_per_item"]
                    final = []
                    catches = people["copilot"]["review_catches"]
                    for r in drafted:
                        if r in truth or chance(seed, "review", item.id, r.describe()) >= catches:
                            if r not in final:
                                final.append(r)
                            continue
                        fix = [t for t in truth if (t.element, t.kind) == (r.element, r.kind)] or [t for t in truth if t.kind == r.kind]
                        final.extend(t for t in fix[:1] if t not in final)
                    for i, t in enumerate(truth):
                        if drafted and t not in final and chance(seed, "review-omit", item.id, i) < catches:
                            final.append(t)
                    if not drafted:
                        person = person_reads(seed, item.id, item.rules, clause_text)
                        hours += manual_rates["analysis_hours_per_item"] + manual_rates["analysis_hours_per_criterion"] * len(truth)
                        final = list(person)
                else:
                    hours += people["autopilot"]["review_hours_per_item"]
                    verified = drafted
                    final = list(drafted)
                    if unknown:
                        covered = {(r.element, r.kind) for r in drafted}
                        rest = tuple(t for t in item.rules if (t.element, t.kind) not in covered)
                        if rest:
                            person = person_reads(seed, item.id, rest, clause_text, who="reviewer")
                            hours += people["autopilot"]["person_hours_per_unknown_criterion"] * len(rest)
                            final += [r for r in person if r not in final]
            # impact
            modules: set[str] = set()
            possible: set[str] = set()
            for r in final:
                if r.element not in cat:
                    continue
                if impact_by == "code_index":
                    imp = index.impact(r.element)
                    modules |= imp.certain
                    possible |= imp.possible
                elif impact_by == "model":
                    modules |= model_impact(seed, "model", item.id, r.element, world.codebase, model_rates)
                else:
                    modules |= model_impact(seed, "analyst", item.id, r.element, world.codebase, manual_rates)
            possible -= modules
            hours += people["autopilot"]["hours_per_possible_module"] * len(possible) if impact_by == "code_index" else 0.0
            if tests_by == "people":
                hours += manual_rates["test_design_hours_per_criterion"] * len(final)
            elif tests_by == "model":
                hours += people["copilot"]["test_review_hours_per_criterion"] * len(final)
            truth_modules = {t: world.codebase.impacted(t.element) for t in truth}
            all_truth_modules = set().union(*truth_modules.values()) if truth_modules else set()
            plan_modules = modules | possible
            spurious = len(plan_modules - all_truth_modules)
            missed = len(all_truth_modules - plan_modules)
            o = ItemOutcome(
                item.id,
                item.scheme,
                item.shape,
                len(truth),
                final,
                len(person),
                len(verified),
                hours,
                len(modules),
                len(possible),
                spurious,
                missed,
                unknown=unknown,
            )
            rel_out.append(o)
            plans[item.id] = ItemPlan(item.id, modules=modules, possible_modules=possible)
            for t, mods in truth_modules.items():
                for m in mods:
                    forgot[(item.id, m)] = forgot.get((item.id, m), False) or chance(seed, "forget", item.id, t.describe(), m) < dev["forget_module"]

        # readiness: the real evaluation over the records this release produced
        stories = [Story(f"PAY-{n + 1}", o.item_id, o.item_id) for n, o in enumerate(rel_out)]
        changes = [Change(i, m, f"c{int(chance(seed, 'commit', i, m) * 10**7):07d}", not forgot.get((i, m), False)) for i, p in plans.items() for m in p.modules | p.possible_modules]
        runs = [TestRun(i, m, "s", True) for i, p in plans.items() for m in p.modules | p.possible_modules]
        gates = [QualityGate(m, True) for m in world.codebase.reads]
        verdict = evaluate(plans, stories, changes, runs, gates, ChangeRecord("CHG-1", True))
        gaps = {(g.item_id, g.module) for g in verdict.gaps if g.missing == "merged change"}

        # the window: person hours before development can start, worked in arrival order
        capacity = people["analysts"] * people["hours_per_day"]
        cum = 0.0
        checklist = manual_rates["checklist_hours_per_release"] / max(1, len(rel_out)) if not gate else 0.0
        for o in rel_out:
            o.hours += checklist
            cum += o.hours
            o.ready_day = int(math.ceil(cum / capacity))
            o.late = o.ready_day > release.window_days

        for o in rel_out:
            item = items[o.item_id]
            final_set = set(o.final)
            for t in item.rules:
                for m in sorted(world.codebase.impacted(t.element)):
                    in_plan = m in plans[o.item_id].modules or m in plans[o.item_id].possible_modules
                    regress = chance(seed, "regress", o.item_id, t.describe(), m) < dev["regression_catches"]
                    o.pairs += 1
                    defect, caught = False, False
                    if not in_plan or t not in final_set:
                        defect, caught = True, regress
                    elif forgot.get((o.item_id, m), False):
                        defect = True
                        if gate:
                            caught = (o.item_id, m) in gaps
                            if caught:
                                o.trace_gaps += 1
                                o.hours += people["autopilot"]["hours_per_trace_gap"]
                        else:
                            p = people["copilot" if family == "copilot" else "manual"]["checklist_catches_forgotten"]
                            caught = chance(seed, "checklist", family, o.item_id, m) < p or regress
                    elif chance(seed, "bug", o.item_id, t.describe(), m) < dev["implementation_bug"]:
                        kinds = _scenario_kinds(t.kind)
                        kind = kinds[int(chance(seed, "bugkind", o.item_id, t.describe(), m) * len(kinds))]
                        defect = True
                        caught = _covered(seed, tests_by, o.item_id, t, kind, o.late) or regress
                    if defect:
                        o.defects += 1
                        if not caught:
                            o.escaped += 1
                    if in_plan and t in final_set:
                        if family == "autopilot":
                            o.traced += 1
                        elif chance(seed, "links", family, o.item_id) < people["copilot" if family == "copilot" else "manual"]["links_recorded"]:
                            o.traced += 1
            if family != "autopilot":
                shipped_wrong = any(forgot.get((o.item_id, m), False) for m in plans[o.item_id].modules)
                p = people["copilot" if family == "copilot" else "manual"]["release_note_false_claims"]
                o.false_note = shipped_wrong or chance(seed, "note", family, o.item_id) < p
        outcomes += rel_out
    return outcomes


def _covered(seed: int, tests_by: str, item_id: str, t: Rule, kind: str, late: bool) -> bool:
    """Whether the test plan has a correct scenario of this kind for this rule."""
    if tests_by == "generated" or kind == "positive":
        return True
    rates = config.world()["people"]["tests"]["late" if late and tests_by == "people" else ("manual" if tests_by == "people" else "model")]
    miss = rates["miss_negative"] if kind == "negative" else rates["miss_boundary"]
    if chance(seed, "tests", tests_by, item_id, t.describe(), kind) < miss:
        return False
    return not (tests_by == "model" and chance(seed, "expected", item_id, t.describe(), kind) < rates.get("wrong_expected", 0.0))


def summarise(outcomes: list[ItemOutcome], releases: int, truth_of: dict[str, set[Rule]]) -> dict[str, Any]:
    n = len(outcomes)
    rules_total = sum(o.truth for o in outcomes)
    wrong = sum(1 for o in outcomes for r in o.final if r not in truth_of[o.item_id])
    money = config.world()["money"]
    hours = sum(o.hours for o in outcomes)
    escaped = sum(o.escaped for o in outcomes)
    return {
        "items": n,
        "rules": rules_total,
        "escaped_per_100": 100 * escaped / n,
        "escaped_items_share": sum(1 for o in outcomes if o.escaped) / n,
        "defects_built_in_per_100": 100 * sum(o.defects for o in outcomes) / n,
        "wrong_criteria_per_100": 100 * wrong / n,
        "missed_modules_per_100": 100 * sum(o.missed_modules for o in outcomes) / n,
        "spurious_modules_per_100": 100 * sum(o.spurious for o in outcomes) / n,
        "hours_per_item": hours / n,
        "late_share": sum(1 for o in outcomes if o.late) / n,
        "median_ready_day": float(median(o.ready_day for o in outcomes)),
        "traced_share": sum(o.traced for o in outcomes) / max(1, sum(o.pairs for o in outcomes)),
        "false_note_claims": sum(1 for o in outcomes if o.false_note) / max(1, releases),
        "person_share": sum(o.person_rules for o in outcomes) / max(1, rules_total),
        "verified_share": sum(o.verified_rules for o in outcomes) / max(1, rules_total),
        "trace_gaps_per_100": 100 * sum(o.trace_gaps for o in outcomes) / n,
        "eur_per_100": 100 * (hours * money["eur_per_person_hour"] + escaped * money["eur_per_escaped_defect"]) / n,
    }
