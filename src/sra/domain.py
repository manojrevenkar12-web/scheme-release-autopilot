"""The shared vocabulary: elements, rules, clauses, change items, drafts and evidence."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from . import config

RuleKind = Literal["mandatory", "max_length", "code_add", "code_remove", "max_amount", "not_allowed"]
RULE_KINDS: tuple[str, ...] = ("mandatory", "max_length", "code_add", "code_remove", "max_amount", "not_allowed")
POSTAL_ADDRESS_PRESENT = "postal_address_present"


@dataclass(frozen=True)
class Element:
    id: str
    kind: str
    mandatory: bool
    max_len: int | None = None
    max: float | None = None
    codes: tuple[str, ...] = ()

    @property
    def message(self) -> str:
        return self.id.split(":", 1)[0]

    @property
    def path(self) -> str:
        return self.id.split(":", 1)[1]

    @property
    def tag(self) -> str:
        return self.path.rsplit("/", 1)[-1]


def load_catalog() -> dict[str, Element]:
    out: dict[str, Element] = {}
    for e in config.catalog()["elements"]:
        out[e["id"]] = Element(e["id"], e["kind"], bool(e.get("mandatory", False)), e.get("max_len"), e.get("max"), tuple(e.get("codes", ())))
    return out


@dataclass(frozen=True)
class Rule:
    """One atomic thing a release changes. The same shape is the world's truth and the platform's criterion."""

    element: str
    kind: str
    value: str | None = None
    condition: str | None = None

    def describe(self) -> str:
        v = f" {self.value}" if self.value is not None else ""
        c = " when the postal address is present" if self.condition else ""
        return f"{self.element} {self.kind}{v}{c}"


@dataclass(frozen=True)
class Clause:
    id: str
    scheme: str
    version: str
    lang: str
    text: str
    message: str
    role: str  # change | previous | other_message | filler (world-only meaning; the platform sees version and text)


@dataclass(frozen=True)
class ChangeItem:
    id: str
    scheme: str
    title: str
    lang: str
    clause_id: str
    rules: tuple[Rule, ...]  # truth: the platform never reads this field
    shape: str


@dataclass
class Release:
    scheme: str
    name: str
    version: str
    previous: str
    lang: str
    window_days: int
    items: list[ChangeItem]
    clauses: dict[str, Clause]


# ---- what a model returns ------------------------------------------------------------------------------------------


class CriterionDraft(BaseModel):
    element_id: str = Field(description="Catalogue id, e.g. pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm")
    rule: RuleKind
    value: str | None = Field(default=None, description="New length, amount or code; null for mandatory or not_allowed")
    conditional: bool = Field(default=False, description="True if the clause applies the rule only under a condition")
    clause_id: str
    quote: str = Field(description="The exact sentence from the clause that states this rule")


class CriteriaDraft(BaseModel):
    criteria: list[CriterionDraft]


# ---- what the platform produces ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Criterion:
    rule: Rule
    clause_id: str
    quote: str
    source: str  # verified | person | unverified


@dataclass
class ItemPlan:
    """Everything the platform hands to development for one change item."""

    item_id: str
    criteria: list[Criterion] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)  # reasons a person had to write criteria
    modules: set[str] = field(default_factory=set)
    possible_modules: set[str] = field(default_factory=set)
    retrieved: list[str] = field(default_factory=list)
