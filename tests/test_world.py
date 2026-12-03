"""The world is what the study claims it is: clauses state their change, the index reads the code correctly."""

from __future__ import annotations

from sra.platform.impact import CodeIndex
from sra.world.world import World, build_world


def test_same_seed_same_world() -> None:
    a, b = build_world(12, "dev"), build_world(12, "dev")
    assert [i.title for r in a.releases for i in r.items] == [i.title for r in b.releases for i in r.items]
    assert a.codebase.files == b.codebase.files


def test_every_change_clause_names_its_element_and_message(world: World) -> None:
    for rel in world.releases:
        for item in rel.items:
            clause = rel.clauses[item.clause_id]
            assert clause.version == rel.version and clause.role == "change"
            for r in item.rules:
                el = world.catalog[r.element]
                assert el.message in clause.text and f"<{el.tag}>" in clause.text
                if r.value:
                    assert r.value in clause.text


def test_code_index_never_misses_a_dependency(world: World, index: CodeIndex) -> None:
    for e in world.catalog:
        truth = world.codebase.impacted(e)
        imp = index.impact(e)
        assert truth <= imp.all, e
        assert imp.certain <= truth, e


def test_heldout_adds_portuguese_and_unseen_wording() -> None:
    w = build_world(101, "heldout")
    assert {r.lang for r in w.releases} == {"en", "es", "pt"}
    titles = " ".join(i.title for r in w.releases for i in r.items)
    assert " of the " in titles  # glossary-unknown English wording appears
