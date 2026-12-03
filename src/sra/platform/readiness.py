"""Traceability and release readiness: every criterion, in every impacted module, must reach a story, a merged
change, a passing test run and a green quality gate, and the release needs an approved change record.

The evidence pack is generated from the records in Jira, Git, qTest, SonarQube and ServiceNow; release notes list only
changes whose chain is complete, so they cannot claim what did not ship."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..domain import ItemPlan


@dataclass(frozen=True)
class Story:
    key: str
    item_id: str
    summary: str


@dataclass(frozen=True)
class Change:
    item_id: str
    module: str
    commit: str
    merged: bool


@dataclass(frozen=True)
class TestRun:
    __test__ = False  # not a pytest class

    item_id: str
    module: str
    scenario_id: str
    passed: bool


@dataclass(frozen=True)
class QualityGate:
    module: str
    passed: bool


@dataclass(frozen=True)
class ChangeRecord:
    number: str
    approved: bool


@dataclass(frozen=True)
class Gap:
    item_id: str
    module: str
    missing: str  # story | merged change | test run | passing test | quality gate


@dataclass
class Readiness:
    ready: bool
    gaps: list[Gap] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    traced: list[tuple[str, str, str, str, str]] = field(default_factory=list)  # item, criterion, module, story, commit
    notes: list[str] = field(default_factory=list)


def evaluate(
    plans: dict[str, ItemPlan],
    stories: list[Story],
    changes: list[Change],
    runs: list[TestRun],
    gates: list[QualityGate],
    record: ChangeRecord | None,
    titles: dict[str, str] | None = None,
    require_quality_gate: bool = True,
    require_change_record: bool = True,
) -> Readiness:
    story_by_item = {s.item_id: s for s in stories}
    merged = {(c.item_id, c.module): c for c in changes if c.merged}
    run_index: dict[tuple[str, str], list[TestRun]] = {}
    for r in runs:
        run_index.setdefault((r.item_id, r.module), []).append(r)
    gate = {g.module: g.passed for g in gates}
    out = Readiness(ready=True)
    for item_id, plan in sorted(plans.items()):
        complete = True
        story = story_by_item.get(item_id)
        for module in sorted(plan.modules | plan.possible_modules):
            missing = None
            if story is None:
                missing = "story"
            elif (item_id, module) not in merged:
                missing = "merged change"
            elif not run_index.get((item_id, module)):
                missing = "test run"
            elif not all(r.passed for r in run_index[(item_id, module)]):
                missing = "passing test"
            elif require_quality_gate and not gate.get(module, False):
                missing = "quality gate"
            if missing:
                out.gaps.append(Gap(item_id, module, missing))
                complete = False
                continue
            assert story is not None
            for c in plan.criteria:
                out.traced.append((item_id, c.rule.describe(), module, story.key, merged[(item_id, module)].commit))
        if complete and plan.criteria and story is not None:
            title = (titles or {}).get(item_id, item_id)
            out.notes.append(f"{title} ({story.key}): " + "; ".join(c.rule.describe() for c in plan.criteria))
    if out.gaps:
        out.ready = False
        out.reasons.append(f"{len(out.gaps)} trace gaps")
    if require_change_record and (record is None or not record.approved):
        out.ready = False
        out.reasons.append("no approved change record")
    return out
