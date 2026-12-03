"""Test scenarios and test messages generated from a verified criterion, by code.

For each criterion the scenarios its kind of rule needs (positive, negative, boundary) are built as message values,
rendered as ISO 20022 XML, and their expected outcome is computed by the same rule engine the release defines, so a
scenario can never expect the opposite of its own criterion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree as ET

from .. import config
from ..domain import Criterion, Element, Rule

NS = {
    "pacs.008": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08",
    "pacs.009": "urn:iso:std:iso:20022:tech:xsd:pacs.009.001.08",
    "pacs.002": "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10",
    "pacs.004": "urn:iso:std:iso:20022:tech:xsd:pacs.004.001.09",
    "camt.056": "urn:iso:std:iso:20022:tech:xsd:camt.056.001.08",
}
ROOT = {"pacs.008": "FIToFICstmrCdtTrf", "pacs.009": "FICdtTrf", "pacs.002": "FIToFIPmtStsRpt", "pacs.004": "PmtRtr", "camt.056": "FIToFIPmtCxlReq"}


@dataclass(frozen=True)
class Scenario:
    id: str
    kind: str  # positive | negative | boundary
    title: str
    values: dict[str, str | None]  # element id -> value; None means absent
    expect: str  # accept | reject


class RuleEngine:
    """The message rules after a release: the catalogue's rules with the release's criteria applied."""

    def __init__(self, catalog: dict[str, Element], rules: list[Rule]) -> None:
        self.catalog = catalog
        self.mandatory = {e.id for e in catalog.values() if e.mandatory}
        self.conditional: set[str] = set()
        self.not_allowed: set[str] = set()
        self.max_len = {e.id: e.max_len for e in catalog.values() if e.max_len}
        self.max_amt = {e.id: e.max for e in catalog.values() if e.max is not None}
        self.codes = {e.id: set(e.codes) for e in catalog.values() if e.kind == "code"}
        for r in rules:
            if r.kind == "mandatory":
                (self.conditional if r.condition else self.mandatory).add(r.element)
            elif r.kind == "not_allowed":
                self.not_allowed.add(r.element)
                self.mandatory.discard(r.element)
            elif r.kind == "max_length" and r.value:
                self.max_len[r.element] = int(r.value)
            elif r.kind == "max_amount" and r.value:
                self.max_amt[r.element] = float(r.value)
            elif r.kind == "code_add" and r.value:
                self.codes.setdefault(r.element, set()).add(r.value)
            elif r.kind == "code_remove" and r.value:
                self.codes.setdefault(r.element, set()).discard(r.value)

    def check(self, message: str, values: dict[str, str | None]) -> list[str]:
        errors: list[str] = []
        for eid, el in self.catalog.items():
            if el.message != message:
                continue
            v = values.get(eid)
            party = eid.split("/PstlAdr/")[0] + "/PstlAdr/" if "/PstlAdr/" in eid else None
            address_present = party is not None and any(values.get(k) for k in values if k.startswith(party))
            if v is None:
                if eid in self.mandatory or (eid in self.conditional and address_present):
                    errors.append(f"{eid} missing")
                continue
            if eid in self.not_allowed:
                errors.append(f"{eid} not allowed")
            if eid in self.max_len and len(v) > int(self.max_len[eid] or 0):
                errors.append(f"{eid} longer than {self.max_len[eid]}")
            if eid in self.max_amt and float(v) > float(self.max_amt[eid] or 0):
                errors.append(f"{eid} above {self.max_amt[eid]}")
            if eid in self.codes and v not in self.codes[eid]:
                errors.append(f"{eid} code {v} not allowed")
        return errors


def _sample(el: Element, engine: RuleEngine) -> str:
    if el.kind == "text":
        return "Madrid"[: engine.max_len.get(el.id) or 35] if "TwnNm" in el.id else "REF-" + el.tag[:8].upper()
    if el.kind == "country":
        return "ES"
    if el.kind == "uuid":
        return "eb6305c9-1f7f-49de-aed0-16487c27b42d"
    if el.kind == "bic":
        return "BSCHESMMXXX"
    if el.kind == "amount":
        return "125.00"
    if el.kind == "code":
        return sorted(engine.codes.get(el.id) or {"CUST"})[0]
    return "X"


def base_message(message: str, engine: RuleEngine) -> dict[str, str | None]:
    """A valid message after the release: every mandatory element present, nothing that is no longer accepted."""
    vals: dict[str, str | None] = {}
    for eid, el in engine.catalog.items():
        if el.message != message:
            continue
        if eid in engine.mandatory or eid in engine.conditional:
            vals[eid] = _sample(el, engine)
    return vals


def scenarios(criterion: Criterion, engine: RuleEngine) -> list[Scenario]:
    r = criterion.rule
    el = engine.catalog[r.element]
    base = base_message(el.message, engine)
    wanted = config.platform()["scenarios"][r.kind]
    out: list[Scenario] = []

    def add(kind: str, title: str, values: dict[str, str | None]) -> None:
        errors = engine.check(el.message, values)
        out.append(Scenario(f"{r.element}#{r.kind}#{kind}", kind, title, values, "reject" if errors else "accept"))

    if r.kind == "mandatory":
        add("positive", f"{el.tag} present is accepted", {**base, r.element: _sample(el, engine)})
        add("negative", f"{el.tag} missing is rejected", {**base, r.element: None})
    elif r.kind == "not_allowed":
        add("negative", f"{el.tag} present is rejected", {**base, r.element: _sample(el, engine)})
        add("positive", f"{el.tag} absent is accepted", {**base, r.element: None})
    elif r.kind == "max_length":
        n = int(r.value or 0)
        add("positive", f"{el.tag} of {max(1, n // 2)} characters is accepted", {**base, r.element: "A" * max(1, n // 2)})
        add("boundary", f"{el.tag} of exactly {n} characters is accepted", {**base, r.element: "A" * n})
        add("negative", f"{el.tag} of {n + 1} characters is rejected", {**base, r.element: "A" * (n + 1)})
    elif r.kind == "max_amount":
        cap = float(r.value or 0)
        add("positive", f"{el.tag} below the maximum is accepted", {**base, r.element: f"{cap / 2:.2f}"})
        add("boundary", f"{el.tag} exactly at {cap:.0f} is accepted", {**base, r.element: f"{cap:.2f}"})
        add("negative", f"{el.tag} above {cap:.0f} is rejected", {**base, r.element: f"{cap + 0.01:.2f}"})
    elif r.kind == "code_add":
        add("positive", f"{el.tag} {r.value} is accepted", {**base, r.element: r.value})
        add("negative", f"{el.tag} with an unknown code is rejected", {**base, r.element: "ZZZZ"})
    elif r.kind == "code_remove":
        add("negative", f"{el.tag} {r.value} is rejected", {**base, r.element: r.value})
        keep = sorted(engine.codes.get(r.element, set()))
        add("positive", f"{el.tag} {keep[0] if keep else ''} is still accepted", {**base, r.element: keep[0] if keep else None})
    return [s for s in out if s.kind in wanted]


def to_xml(message: str, values: dict[str, str | None]) -> str:
    """Render element values as an ISO 20022 document (paths as nested elements, amounts with a currency)."""
    root = ET.Element("Document", {"xmlns": NS[message]})
    body = ET.SubElement(root, ROOT[message])
    for eid in sorted(k for k, v in values.items() if v is not None):
        path = eid.split(":", 1)[1].split("/")
        node = body
        for part in path:
            child = node.find(part)
            node = child if child is not None else ET.SubElement(node, part)
        node.text = values[eid]
        if path[-1].endswith("Amt"):
            node.set("Ccy", "EUR")
    return ET.tostring(root, encoding="unicode")


def from_xml(message: str, xml: str) -> dict[str, str | None]:
    root = ET.fromstring(xml)
    body = root[0]
    out: dict[str, str | None] = {}

    def local(tag: str) -> str:
        return tag.split("}", 1)[-1]

    def walk(node: Any, path: list[str]) -> None:
        kids = list(node)
        if not kids:
            out[f"{message}:{'/'.join(path)}"] = node.text
            return
        for k in kids:
            walk(k, [*path, local(k.tag)])

    for k in body:
        walk(k, [local(k.tag)])
    return out
