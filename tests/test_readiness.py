"""Readiness holds for every missing link, and release notes only list complete chains."""

from __future__ import annotations

from sra.connectors.evidence import confluence_storage, markdown
from sra.domain import Criterion, ItemPlan, Rule
from sra.platform.readiness import Change, ChangeRecord, QualityGate, Story, TestRun, evaluate

R = Rule("pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm", "mandatory")


def _plans() -> dict[str, ItemPlan]:
    return {
        "a": ItemPlan("a", criteria=[Criterion(R, "C-1", "q", "verified")], modules={"m1", "m2"}),
        "b": ItemPlan("b", criteria=[Criterion(R, "C-2", "q", "verified")], modules={"m1"}),
    }


def _records(**drop: bool) -> tuple[list[Story], list[Change], list[TestRun], list[QualityGate]]:
    stories = [Story("PAY-1", "a", "a"), Story("PAY-2", "b", "b")]
    changes = [Change("a", "m1", "c1", True), Change("a", "m2", "c2", not drop.get("unmerged")), Change("b", "m1", "c3", True)]
    runs = [TestRun("a", "m1", "s", True), TestRun("a", "m2", "s", not drop.get("failed")), TestRun("b", "m1", "s", True)]
    gates = [QualityGate("m1", True), QualityGate("m2", not drop.get("red"))]
    return stories, changes, runs, gates


def test_all_linked_is_ready() -> None:
    r = evaluate(_plans(), *_records(), ChangeRecord("CHG1", True))
    assert r.ready and len(r.traced) == 3 and len(r.notes) == 2


def test_each_missing_link_holds() -> None:
    for flag, missing in (("unmerged", "merged change"), ("failed", "passing test"), ("red", "quality gate")):
        r = evaluate(_plans(), *_records(**{flag: True}), ChangeRecord("CHG1", True))
        assert not r.ready and r.gaps[0].missing == missing and r.gaps[0].module == "m2"
        assert len(r.notes) == 1  # item a is not complete, so the notes do not claim it


def test_missing_story_and_change_record() -> None:
    stories, changes, runs, gates = _records()
    r = evaluate(_plans(), stories[1:], changes, runs, gates, None)
    assert not r.ready and {g.missing for g in r.gaps} == {"story"} and "no approved change record" in r.reasons


def test_evidence_renders() -> None:
    r = evaluate(_plans(), *_records(unmerged=True), ChangeRecord("CHG1", True))
    md, html = markdown("cbpr", r), confluence_storage("cbpr", r)
    assert "**Verdict:** hold" in md and "| a | m2 | merged change |" in md
    assert 'ac:name="status"' in html and "HOLD" in html
