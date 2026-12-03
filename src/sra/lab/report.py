"""REPORT.md, the README results block and the console's data, all generated from reports/*.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import config
from .snapshot import sample

MAIN = ["manual", "copilot", "autopilot"]
ABLATIONS = ["autopilot", "no_quote_check", "model_impact", "model_tests", "no_trace_gate"]
LANGS = {"en": "English", "es": "Spanish", "pt": "Portuguese"}


def _eur(x: float) -> str:
    return f"€{x:,.0f}"


def _load(split: str) -> dict[str, Any] | None:
    p = config.REPORTS / f"{split}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _main_table(res: dict[str, Any]) -> list[str]:
    lines = [
        "| Per 100 change items | Defects reaching production (95% CI) | Items shipped with a defect | Wrong criteria reaching development "
        "| Person hours per item (95% CI) | Items late for development | Requirements traced end to end | Cost (hours + defects) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for k in MAIN:
        m, ci = res["designs"][k], res["ci"][k]
        name = f"**{m['label']}**" if k == "autopilot" else m["label"]
        lines.append(
            f"| {name} | {m['escaped_per_100']:.1f} ({ci['escaped_per_100'][0]:.1f}–{ci['escaped_per_100'][1]:.1f}) | {100 * m['escaped_items_share']:.1f}% | "
            f"{m['wrong_criteria_per_100']:.1f} | {m['hours_per_item']:.1f} ({ci['hours_per_item'][0]:.1f}–{ci['hours_per_item'][1]:.1f}) | {100 * m['late_share']:.0f}% | "
            f"{100 * m['traced_share']:.0f}% | {_eur(m['eur_per_100'])} |"
        )
    return lines


def _gates_table(res: dict[str, Any]) -> list[str]:
    lines = ["| Gate | Value | Limit | |", "|---|---|---|---|"]
    for g in res["gates"]["platform"]:
        lines.append(f"| {g['gate']} | {g['value']} | {g['op']} {g['limit']} | {'pass' if g['pass'] else '**FAIL**'} |")
    return lines


def _ablation_table(res: dict[str, Any]) -> list[str]:
    lines = [
        "| Design | Defects reaching production / 100 | Wrong criteria / 100 | Modules missed / 100 | Person hours per item | Release-note claims without a merged change, per release |",
        "|---|---|---|---|---|---|",
    ]
    for k in ABLATIONS:
        m = res["designs"][k]
        lines.append(f"| {m['label']} | {m['escaped_per_100']:.1f} | {m['wrong_criteria_per_100']:.1f} | {m['missed_modules_per_100']:.1f} | {m['hours_per_item']:.2f} | {m['false_note_claims']:.1f} |")
    return lines


def _lang_table(res: dict[str, Any]) -> list[str]:
    lines = [
        "| Language of the rulebook | Change items | Criteria verified from the quote | Criteria a person wrote | Defects reaching production / 100 | Person hours per item |",
        "|---|---|---|---|---|---|",
    ]
    for r in res["by_language"]:
        lines.append(f"| {LANGS.get(r['lang'], r['lang'])} | {r['items']} | {100 * r['verified_share']:.0f}% | {100 * r['person_share']:.0f}% | {r['escaped_per_100']:.1f} | {r['hours_per_item']:.2f} |")
    return lines


def _block(dev: dict[str, Any], held: dict[str, Any] | None) -> list[str]:
    m, b = dev["designs"]["autopilot"], dev["designs"]["manual"]
    out = [
        f"**Development seeds {', '.join(map(str, dev['seeds']))}: {dev['items']} change items ({dev['rules']} rule changes) across {dev['releases']} scheme releases.** "
        "Same luck for every design: the same bugs, the same forgotten modules, the same regression catches.",
        "",
        *_main_table(dev),
        "",
        f"- **Quality:** {m['escaped_per_100']:.1f} defects reach production per 100 change items, against {b['escaped_per_100']:.1f} by hand "
        f"(paired difference {dev['paired_escaped_diff_per_100'][0]:.1f} to {dev['paired_escaped_diff_per_100'][1]:.1f}, 95% CI). A defect is one module handling one rule wrong.",
        f"- **Effort:** {m['hours_per_item']:.1f} person hours per change item instead of {b['hours_per_item']:.1f}; "
        f"{100 * b['late_share']:.0f}% of items miss the {config.world()['schemes']['cbpr']['window_days']}-day analysis window by hand, {100 * m['late_share']:.0f}% with the autopilot.",
        f"- **Evidence:** {100 * m['traced_share']:.0f}% of rule-module pairs carry a story, a merged change and a passing test, against {100 * b['traced_share']:.0f}% recorded by hand; "
        f"release notes claim nothing that did not merge ({b['false_note_claims']:.1f} such claims per release by hand).",
        f"- **Where people still work:** {100 * m['person_share']:.0f}% of rule changes could not be proven from their quote and were written by a person.",
        "",
        "**Gates** (set on these seeds before the held-out run):",
        "",
        *_gates_table(dev),
        "",
        "**What each safeguard buys** (development seeds):",
        "",
        *_ablation_table(dev),
        "",
        "**By rulebook language** (autopilot, development seeds):",
        "",
        *_lang_table(dev),
    ]
    if held:
        hm, hb = held["designs"]["autopilot"], held["designs"]["manual"]
        out += [
            "",
            f"**Held-out seeds {', '.join(map(str, held['seeds']))}: {held['items']} change items across {held['releases']} releases, run once** (`reports/heldout.lock`). "
            "A fourth scheme with a Portuguese rulebook the glossary does not cover (Pix), and English clauses that name elements in wording the glossary has never seen.",
            "",
            *_main_table(held),
            "",
            *_gates_table(held),
            "",
            *_ablation_table(held),
            "",
            *_lang_table(held),
            "",
            f"Held-out: {hm['escaped_per_100']:.1f} defects per 100 items against {hb['escaped_per_100']:.1f} by hand; {100 * hm['person_share']:.0f}% of rule changes went to a person.",
        ]
    return out


def write_all() -> list[Path]:
    dev = _load("dev")
    if dev is None:
        raise SystemExit("run `python -m sra.cli run dev` first")
    held = _load("heldout")
    block = _block(dev, held)
    written: list[Path] = []
    report = config.ROOT / "REPORT.md"
    body = ["# Report", "", "Generated by `python -m sra.cli report` from `reports/*.json`. Do not edit.", "", *block, ""]
    for split, res in (("dev", dev), ("heldout", held)):
        if not res:
            continue
        body += [f"## All metrics, {split}", "", "| Metric | " + " | ".join(res["designs"]) + " |", "|---|" + "---|" * len(res["designs"])]
        keys = [k for k in next(iter(res["designs"].values())) if k != "label"]
        for k in keys:
            body.append(f"| {k} | " + " | ".join(f"{v[k]:,.3f}" if isinstance(v[k], float) else str(v[k]) for v in res["designs"].values()) + " |")
        body += ["", f"### By scheme, {split}", "", "| Scheme | Design | Items | Defects / 100 | Hours per item |", "|---|---|---|---|---|"]
        for s, rows in res["by_scheme"].items():
            for d, v in rows.items():
                body.append(f"| {s} | {d} | {v['items']} | {v['escaped_per_100']} | {v['hours_per_item']} |")
        body.append("")
    report.write_text("\n".join(body), encoding="utf-8")
    written.append(report)

    readme = config.ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    a, b = "<!-- results:start -->", "<!-- results:end -->"
    if a in text and b in text:
        head, rest = text.split(a, 1)
        _, tail = rest.split(b, 1)
        readme.write_text(head + a + "\n" + "\n".join(block) + "\n" + b + tail, encoding="utf-8")
        written.append(readme)

    data = config.ROOT / "web" / "public" / "data" / "report.json"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text(json.dumps({"dev": dev, "heldout": held, "sample": sample()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    written.append(data)
    return written
