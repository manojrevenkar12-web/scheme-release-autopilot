"""One world per seed: the releases a season publishes, the platform's code, and the truth behind both."""

from __future__ import annotations

from dataclasses import dataclass

from .. import config
from ..domain import Element, Release, load_catalog
from .codebase import Codebase, build_codebase
from .rulebook import ClauseTruth, build_release


@dataclass
class World:
    seed: int
    split: str
    catalog: dict[str, Element]
    releases: list[Release]
    clause_truth: dict[str, ClauseTruth]
    codebase: Codebase


def build_world(seed: int, split: str) -> World:
    catalog = load_catalog()
    spec = config.world()["splits"][split]
    releases: list[Release] = []
    truth: dict[str, ClauseTruth] = {}
    for scheme in spec["schemes"]:
        rel, t = build_release(seed, scheme, float(spec["paraphrase"]), catalog)
        releases.append(rel)
        truth.update(t)
    return World(seed, split, catalog, releases, truth, build_codebase(seed, catalog))
