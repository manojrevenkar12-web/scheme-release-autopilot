"""Scheme releases with hidden truth: what each change item really changes, written as rulebook clauses.

Every release also carries the clauses that make reading hard: the previous version of the same rule, the same element
in another message, and clauses that change nothing."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import config
from ..domain import POSTAL_ADDRESS_PRESENT, ChangeItem, Clause, Element, Release, Rule
from ..rng import keyed

DATES = {"en": "22 November 2027", "es": "22 de noviembre de 2027", "pt": "22 de novembro de 2027"}
PAIRS = [
    ("pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm", "pacs.008:CdtTrfTxInf/Cdtr/PstlAdr/TwnNm"),
    ("pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/Ctry", "pacs.008:CdtTrfTxInf/Cdtr/PstlAdr/Ctry"),
    ("pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/PstCd", "pacs.008:CdtTrfTxInf/Cdtr/PstlAdr/PstCd"),
]
LENGTHS = [16, 35, 70, 140, 280]
AMOUNTS = [50000, 150000, 500000, 999999999]


@dataclass(frozen=True)
class ClauseTruth:
    """What a clause states, so a simulated reader that cites the wrong clause reads the wrong thing."""

    clause_id: str
    rules: tuple[Rule, ...]
    element: str


def _fmt(n: float | int) -> str:
    return str(int(n))


def _counterpart(element_id: str, catalog: dict[str, Element]) -> str | None:
    """The same element in another message, if the catalogue has one (the trap for a careless reader)."""
    msg, path = element_id.split(":", 1)
    for other in ("pacs.009", "pacs.008"):
        if other != msg and f"{other}:{path}" in catalog:
            return f"{other}:{path}"
    return None


def _candidates(shape: str, messages: list[str], catalog: dict[str, Element]) -> list[str]:
    new_codes = config.catalog().get("new_codes", {})
    out: list[str] = []
    for e in catalog.values():
        if e.message not in messages:
            continue
        if shape == "mandatory" and not e.mandatory and e.kind in ("text", "country", "uuid", "code", "bic"):
            out.append(e.id)
        elif shape == "conditional_mandatory" and "/PstlAdr/" in e.id and not e.id.endswith("AdrLine"):
            out.append(e.id)
        elif shape == "max_length" and e.kind == "text":
            out.append(e.id)
        elif shape in ("code_add", "code_add_remove") and e.kind == "code" and e.id in new_codes:
            out.append(e.id)
        elif shape == "max_amount" and e.kind == "amount":
            out.append(e.id)
        elif shape == "not_allowed" and (e.id.endswith("AdrLine") or e.id.endswith("UltmtDbtr/Nm")):
            out.append(e.id)
        elif shape == "pair_mandatory" and any(e.id == a for a, _ in PAIRS):
            out.append(e.id)
    return sorted(out)


def build_release(seed: int, scheme: str, paraphrase: float, catalog: dict[str, Element]) -> tuple[Release, dict[str, ClauseTruth]]:
    w = config.world()
    s = w["schemes"][scheme]
    lang = s["lang"]
    tpl = w["templates"][lang]
    terms = w["terms"]
    rng = keyed(seed, "release", scheme)
    n_items = int(max(8, rng.poisson(s["items"])))
    shapes = list(w["change_mix"])
    probs = np.array([w["change_mix"][k] for k in shapes], dtype=float)
    probs = probs / probs.sum()
    new_codes = config.catalog().get("new_codes", {})

    used: set[str] = set()
    used_codes: set[tuple[str, str]] = set()
    drafts: list[tuple[str, str, tuple[Rule, ...], str, str, bool]] = []  # (role, text, rules, element, message, paraphrased)
    items_meta: list[tuple[str, int, tuple[Rule, ...], str, str]] = []  # (shape, draft index, rules, element, title term)

    def term(eid: str, alt: bool) -> str:
        t = terms[eid]
        return str(t["alt"] if (alt and lang == "en") else t[lang])

    attempts = 0
    while len(items_meta) < n_items and attempts < n_items * 20:
        attempts += 1
        shape = str(rng.choice(shapes, p=probs))
        cands = [c for c in _candidates(shape, s["messages"], catalog) if c not in used]
        if not cands:
            continue
        eid = str(rng.choice(cands))
        el = catalog[eid]
        alt = bool(rng.random() < paraphrase)
        fill = {"date": DATES[lang], "term": term(eid, alt), "tag": el.tag, "msg": el.message, "cond": ""}
        rules: tuple[Rule, ...]
        prev_key, prev_fill = "prev_optional", dict(fill)
        if shape == "mandatory":
            rules = (Rule(eid, "mandatory"),)
            text = tpl["mandatory"].format(**fill)
        elif shape == "conditional_mandatory":
            rules = (Rule(eid, "mandatory", None, POSTAL_ADDRESS_PRESENT),)
            text = tpl["mandatory"].format(**{**fill, "cond": tpl["cond"]})
        elif shape == "pair_mandatory":
            other = dict(PAIRS)[eid]
            if other in used:
                continue
            used.add(other)
            rules = (Rule(eid, "mandatory"), Rule(other, "mandatory"))
            text = tpl["pair_mandatory"].format(**fill, term2=term(other, alt), tag2=catalog[other].tag)
        elif shape == "max_length":
            old = int(el.max_len or 35)
            new = int(rng.choice([x for x in LENGTHS if x != old]))
            rules = (Rule(eid, "max_length", str(new)),)
            text = tpl["max_length"].format(**fill, old=old, new=new)
            prev_key, prev_fill = "prev_max_length", {**fill, "old": str(old)}
        elif shape == "max_amount":
            old = int(el.max or 100000)
            new = int(rng.choice([x for x in AMOUNTS if x != old]))
            rules = (Rule(eid, "max_amount", _fmt(new)),)
            text = tpl["max_amount"].format(**fill, old=_fmt(old), new=_fmt(new))
            prev_key, prev_fill = "prev_max_amount", {**fill, "old": _fmt(old)}
        elif shape in ("code_add", "code_add_remove"):
            free = [c for c in new_codes[eid] if (eid, c) not in used_codes]
            if not free:
                continue
            code = str(rng.choice(free))
            used_codes.add((eid, code))
            prev_key, prev_fill = "prev_codes", {**fill, "codes": ", ".join(el.codes)}
            if shape == "code_add":
                rules = (Rule(eid, "code_add", code),)
                text = tpl["code_add"].format(**fill, code=code)
            else:
                gone = str(rng.choice(list(el.codes)))
                rules = (Rule(eid, "code_add", code), Rule(eid, "code_remove", gone))
                text = tpl["code_add_remove"].format(**fill, code=code, code2=gone)
        else:  # not_allowed
            rules = (Rule(eid, "not_allowed"),)
            text = tpl["not_allowed"].format(**fill)
        used.add(eid)
        idx = len(drafts)
        drafts.append(("change", text, rules, eid, el.message, alt))
        # the same element in the previous version of the rulebook
        prev_rules: tuple[Rule, ...] = ()
        if prev_key == "prev_max_length":
            prev_rules = (Rule(eid, "max_length", str(prev_fill["old"])),)
        elif prev_key == "prev_max_amount":
            prev_rules = (Rule(eid, "max_amount", str(prev_fill["old"])),)
        drafts.append(("previous", tpl[prev_key].format(**prev_fill), prev_rules, eid, el.message, alt))
        # the same element in another message, changed differently
        twin = _counterpart(eid, catalog)
        if twin and twin in terms and rng.random() < w["distractor_rate"]:
            tel = catalog[twin]
            tfill = {**fill, "term": term(twin, alt), "tag": tel.tag, "msg": tel.message}
            if shape in ("max_length", "max_amount"):
                k = "max_length" if shape == "max_length" else "max_amount"
                o = tel.max_len if k == "max_length" else tel.max
                n = int(rng.choice(LENGTHS if k == "max_length" else AMOUNTS))
                drafts.append(("other_message", tpl[k].format(**tfill, old=_fmt(o or 0), new=_fmt(n)), (Rule(twin, k, _fmt(n)),), twin, tel.message, alt))
            else:
                drafts.append(("other_message", tpl["mandatory"].format(**tfill), (Rule(twin, "mandatory"),), twin, tel.message, alt))
        title_term = term(eid, alt)
        items_meta.append((shape, idx, rules, eid, title_term))

    # clauses that change nothing
    pool = sorted(e for e in catalog if catalog[e].message in s["messages"] and e in terms and e not in used)
    for _ in range(int(len(items_meta) * w["filler_clauses_per_item"])):
        eid = str(rng.choice(pool))
        el = catalog[eid]
        drafts.append(("filler", tpl["filler"].format(term=terms[eid][lang], tag=el.tag, msg=el.message), (), eid, el.message, False))

    order = rng.permutation(len(drafts))
    clause_ids: dict[int, str] = {}
    clauses: dict[str, Clause] = {}
    truth: dict[str, ClauseTruth] = {}
    for pos, d in enumerate(order):
        role, text, rules, eid, msg, _alt = drafts[int(d)]
        version = s["previous"] if role == "previous" else s["version"]
        cid = f"{scheme.upper()}-{version}-{pos + 1:03d}"
        clause_ids[int(d)] = cid
        clauses[cid] = Clause(cid, scheme, version, lang, text, msg, role)
        truth[cid] = ClauseTruth(cid, rules, eid)

    titles = w["titles"][lang]
    items: list[ChangeItem] = []
    for n, (shape, idx, rules, eid, title_term) in enumerate(items_meta):
        cr = f"CR-{scheme.upper()}-{1000 + n * 7 + int(seed % 7)}"
        title = titles.format(cr=cr, term=title_term, tag=catalog[eid].tag, msg=catalog[eid].message)
        items.append(ChangeItem(f"{scheme}-{seed}-{n:03d}", scheme, title, lang, clause_ids[idx], rules, shape))
    release = Release(scheme, s["name"], s["version"], s["previous"], lang, int(s["window_days"]), items, clauses)
    return release, truth
