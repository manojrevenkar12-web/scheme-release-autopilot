"""Retrieval finds the change clause; generated scenarios agree with the rule engine; XML round-trips."""

from __future__ import annotations

from sra import config
from sra.domain import Criterion
from sra.platform.retrieval import ClauseIndex
from sra.platform.testgen import RuleEngine, from_xml, scenarios, to_xml
from sra.world.world import World


def test_change_clause_is_retrieved(world: World) -> None:
    k = config.platform()["retrieval"]["top_k"]
    found = total = 0
    for rel in world.releases:
        idx = ClauseIndex(list(rel.clauses.values()))
        for item in rel.items:
            hits = idx.search(item.title, k, rel.version)
            total += 1
            found += item.clause_id in [h.clause.id for h in hits]
    assert found / total >= 0.95


def test_version_filter(world: World) -> None:
    rel = world.releases[0]
    idx = ClauseIndex(list(rel.clauses.values()))
    hits = idx.search(rel.items[0].title, 10, rel.previous)
    assert hits and all(h.clause.version == rel.previous for h in hits)


def test_generated_scenarios_expect_what_the_rule_says(world: World) -> None:
    for rel in world.releases:
        crit = [Criterion(r, i.clause_id, "", "verified") for i in rel.items for r in i.rules]
        engine = RuleEngine(world.catalog, [c.rule for c in crit])
        for c in crit:
            ss = scenarios(c, engine)
            assert {s.kind for s in ss} == set(config.platform()["scenarios"][c.rule.kind]), c.rule
            for s in ss:
                want = "reject" if s.kind == "negative" else "accept"
                assert s.expect == want, (c.rule, s.title, engine.check(world.catalog[c.rule.element].message, s.values))


def test_xml_round_trip(world: World) -> None:
    rel = world.releases[0]
    engine = RuleEngine(world.catalog, [])
    c = Criterion(rel.items[0].rules[0], "", "", "verified")
    s = scenarios(c, engine)[0]
    msg = world.catalog[c.rule.element].message
    xml = to_xml(msg, s.values)
    assert xml.startswith("<Document") and "urn:iso:std:iso:20022" in xml
    assert from_xml(msg, xml) == {k: v for k, v in s.values.items() if v is not None}
