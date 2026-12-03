"""Delivery artifacts rendered from verified criteria: a Jira story with Gherkin acceptance criteria, test scenarios
and the source quote for each line, so a reviewer can check every sentence against the rulebook."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain import Criterion, Element, ItemPlan
from .testgen import RuleEngine, Scenario, scenarios


@dataclass(frozen=True)
class StoryDraft:
    summary: str
    description: str
    gherkin: list[str]
    scenarios: list[Scenario]
    labels: list[str]


def _gherkin(c: Criterion, el: Element) -> list[str]:
    r = c.rule
    given = f"Given a {el.message} message" + (" with the postal address present" if r.condition else "")
    if r.kind == "mandatory":
        return [given, f"When {el.tag} is missing", "Then the message is rejected"]
    if r.kind == "not_allowed":
        return [given, f"When {el.tag} is present", "Then the message is rejected"]
    if r.kind == "max_length":
        return [given, f"When {el.tag} has {int(r.value or 0) + 1} characters", f"Then the message is rejected, and {r.value} characters are accepted"]
    if r.kind == "max_amount":
        return [given, f"When {el.tag} is above {r.value}", f"Then the message is rejected, and exactly {r.value} is accepted"]
    if r.kind == "code_add":
        return [given, f"When {el.tag} is {r.value}", "Then the message is accepted"]
    return [given, f"When {el.tag} is {r.value}", "Then the message is rejected"]


def render(plan: ItemPlan, title: str, scheme: str, catalog: dict[str, Element], release_rules: list[Criterion]) -> StoryDraft:
    engine = RuleEngine(catalog, [c.rule for c in release_rules])
    gherkin: list[str] = []
    tests: list[Scenario] = []
    quotes: list[str] = []
    for c in plan.criteria:
        el = catalog[c.rule.element]
        gherkin += [f"Scenario: {el.tag} {c.rule.kind.replace('_', ' ')}", *_gherkin(c, el), ""]
        tests += scenarios(c, engine)
        quotes.append(f'- {c.clause_id}: "{c.quote}"')
    modules = sorted(plan.modules | plan.possible_modules)
    desc = "\n".join(
        [
            f"Scheme change {plan.item_id}.",
            "",
            "Source sentences:",
            *quotes,
            "",
            "Impacted modules (from the code index): " + ", ".join(modules),
            *([f"Needs a person: {r}" for r in plan.unknown]),
        ]
    )
    return StoryDraft(title, desc, gherkin, tests, [scheme, "scheme-release", *(["needs-review"] if plan.unknown else [])])
