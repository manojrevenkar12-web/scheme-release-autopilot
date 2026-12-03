"""The study is deterministic, designs share their luck, the boundaries hold, and held-out runs once."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from sra import config
from sra.lab import study
from sra.rng import chance
from sra.sim.deliver import run_design
from sra.world.world import World

SRC = Path(__file__).resolve().parents[1] / "src" / "sra"


def test_designs_are_deterministic(world: World) -> None:
    a = run_design(world, "autopilot")
    b = run_design(world, "autopilot")
    assert [(o.item_id, o.escaped, round(o.hours, 6)) for o in a] == [(o.item_id, o.escaped, round(o.hours, 6)) for o in b]


def test_same_luck_for_every_design(world: World) -> None:
    # the draws carry no design name: a bug in module m for rule r is the same bug for every design
    assert chance(11, "bug", "item", "rule", "m") == chance(11, "bug", "item", "rule", "m")
    outs = {d: run_design(world, d) for d in ("autopilot", "no_trace_gate")}
    # these two differ only in the trace gate, so they build in exactly the same defects
    assert [o.defects for o in outs["autopilot"]] == [o.defects for o in outs["no_trace_gate"]]
    assert sum(o.escaped for o in outs["autopilot"]) <= sum(o.escaped for o in outs["no_trace_gate"])


def test_platform_never_reads_the_world() -> None:
    for p in (SRC / "platform").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"from \.\.(world|sim|lab)", text), p
        assert "config.world()" not in text, p
    assert "rules" not in (SRC / "platform" / "pipeline.py").read_text(encoding="utf-8").split("class ItemView")[1].split("class Autopilot")[0]


def test_dev_study_passes_its_gates() -> None:
    res = study.run_split("dev")
    assert res["gates"]["platform_pass"], res["gates"]
    d = res["designs"]
    assert d["autopilot"]["escaped_per_100"] < d["no_trace_gate"]["escaped_per_100"] < d["manual"]["escaped_per_100"]
    assert d["no_quote_check"]["wrong_criteria_per_100"] > d["autopilot"]["wrong_criteria_per_100"]


def test_heldout_runs_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "REPORTS", tmp_path)
    monkeypatch.setattr(study, "run_split", lambda split: {"split": split, "seeds": [1], "gates": {"platform_pass": True}})
    study.run_heldout_once()
    assert (tmp_path / "heldout.lock").exists()
    with pytest.raises(study.HeldOutLocked):
        study.run_heldout_once()
