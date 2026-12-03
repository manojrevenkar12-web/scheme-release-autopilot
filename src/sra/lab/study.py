"""The study: every design on every seed of a split, the same luck for all, gates checked against the baseline.

The held-out split runs once. The lock file records when and on which code; a second run refuses (ADR 0006)."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

import numpy as np

from .. import config
from ..domain import Rule
from ..sim.deliver import ItemOutcome, run_design, summarise
from ..world.world import build_world

LOCK = "heldout.lock"


class HeldOutLocked(RuntimeError):
    pass


def _bootstrap(a: list[float], b: list[float] | None = None, n: int = 2000, seed: int = 7) -> tuple[float, float]:
    """95% interval of the mean (or of the paired mean difference a - b), resampling change items."""
    x = np.array(a, dtype=float) - (np.array(b, dtype=float) if b is not None else 0.0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n, len(x)))
    means = x[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _gates(metrics: dict[str, dict[str, Any]]) -> dict[str, Any]:
    d = config.designs()
    base, plat = d["baseline"], d["platform"]
    rows = []
    for g in config.gates()["gates"]:
        v = float(metrics[plat][g["metric"]])
        if g.get("relative"):
            b = float(metrics[base][g["metric"]])
            v = v / b if b else 0.0
        ok = v <= g["limit"] if g["op"] == "<=" else v >= g["limit"]
        rows.append({"gate": g["name"], "metric": g["metric"], "value": round(v, 3), "op": g["op"], "limit": g["limit"], "pass": bool(ok)})
    return {"platform": rows, "platform_pass": all(r["pass"] for r in rows)}


def _by_language(outcomes: list[ItemOutcome], langs: dict[str, str]) -> list[dict[str, Any]]:
    acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for o in outcomes:
        a = acc[langs[o.scheme]]
        a["items"] += 1
        a["rules"] += o.truth
        a["verified"] += o.verified_rules
        a["person"] += o.person_rules
        a["escaped"] += o.escaped
        a["hours"] += o.hours
    return [
        {
            "lang": lang,
            "items": int(a["items"]),
            "rules": int(a["rules"]),
            "verified_share": round(a["verified"] / max(1, a["rules"]), 3),
            "person_share": round(a["person"] / max(1, a["rules"]), 3),
            "escaped_per_100": round(100 * a["escaped"] / max(1, a["items"]), 1),
            "hours_per_item": round(a["hours"] / max(1, a["items"]), 2),
        }
        for lang, a in sorted(acc.items())
    ]


def run_split(split: str) -> dict[str, Any]:
    d = config.designs()
    seeds = config.seeds()[split]
    pooled: dict[str, list[ItemOutcome]] = defaultdict(list)
    truth: dict[str, set[Rule]] = {}
    releases = 0
    langs: dict[str, str] = {}
    shapes: dict[str, str] = {}
    for seed in seeds:
        world = build_world(seed, split)
        releases += len(world.releases)
        for r in world.releases:
            langs[r.scheme] = r.lang
            for i in r.items:
                truth[i.id] = set(i.rules)
                shapes[i.id] = i.shape
        for design in d["order"]:
            pooled[design] += run_design(world, design)
    metrics = {k: summarise(v, releases, truth) for k, v in pooled.items()}
    base, plat = d["baseline"], d["platform"]
    ci = {}
    for design in d["order"]:
        ci[design] = {
            "escaped_per_100": [100 * x for x in _bootstrap([o.escaped for o in pooled[design]])],
            "hours_per_item": _bootstrap([o.hours for o in pooled[design]]),
        }
    diff = _bootstrap([o.escaped for o in pooled[plat]], [o.escaped for o in pooled[base]])
    by_scheme: dict[str, dict[str, Any]] = {}
    for scheme in sorted({o.scheme for o in pooled[plat]}):
        sub = {k: [o for o in v if o.scheme == scheme] for k, v in pooled.items()}
        by_scheme[scheme] = {k: summarise(v, len(seeds), truth) for k, v in sub.items() if v}
    return {
        "split": split,
        "seeds": seeds,
        "items": len(truth),
        "rules": sum(len(v) for v in truth.values()),
        "releases": releases,
        "designs": {k: {"label": d["designs"][k]["label"], **{m: round(float(x), 4) for m, x in v.items()}} for k, v in metrics.items()},
        "ci": ci,
        "paired_escaped_diff_per_100": [round(100 * diff[0], 2), round(100 * diff[1], 2)],
        "by_language": _by_language(pooled[plat], langs),
        "by_scheme": {s: {k: {"escaped_per_100": round(v["escaped_per_100"], 2), "hours_per_item": round(v["hours_per_item"], 2), "items": v["items"]} for k, v in m.items()} for s, m in by_scheme.items()},
        "gates": _gates(metrics),
    }


def write(split: str, res: dict[str, Any]) -> None:
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / f"{split}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def code_fingerprint() -> str:
    h = hashlib.sha256()
    for p in sorted((config.ROOT / "src").rglob("*.py")) + sorted(config.CONFIG.glob("*.yml")):
        h.update(p.relative_to(config.ROOT).as_posix().encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def run_heldout_once() -> dict[str, Any]:
    lock = config.REPORTS / LOCK
    if lock.exists():
        raise HeldOutLocked(f"the held-out split already ran ({lock.read_text(encoding='utf-8').strip()}); a new held-out run needs new seeds (SKILLS.md)")
    res = run_split("heldout")
    write("heldout", res)
    lock.write_text(json.dumps({"ran": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "seeds": res["seeds"], "code": code_fingerprint()}) + "\n", encoding="utf-8")
    return res
