"""The verifier proves every true criterion from its quote, and rejects each kind of reading mistake."""

from __future__ import annotations

import pytest

from sra.domain import Clause, CriteriaDraft, CriterionDraft
from sra.platform.criteria import Verifier
from sra.platform.glossary import default_glossary
from sra.world.reader_sim import other_party
from sra.world.world import World

V = "2027"


def _truth_draft(world: World, item_id: str) -> tuple[CriteriaDraft, dict[str, Clause], str, str]:
    rel = next(r for r in world.releases for i in r.items if i.id == item_id)
    item = next(i for i in rel.items if i.id == item_id)
    c = rel.clauses[item.clause_id]
    d = CriteriaDraft(criteria=[CriterionDraft(element_id=r.element, rule=r.kind, value=r.value, conditional=r.condition is not None, clause_id=c.id, quote=c.text) for r in item.rules])  # type: ignore[arg-type]
    return d, {c.id: c}, rel.version, rel.lang


def test_truth_always_verifies(world: World) -> None:
    v = Verifier(world.catalog, default_glossary())
    for rel in world.releases:
        for item in rel.items:
            d, clauses, version, lang = _truth_draft(world, item.id)
            out = v.verify(d, clauses, version, lang)
            assert not out.reasons, (item.title, out.reasons)
            assert {c.rule for c in out.criteria} == set(item.rules)


def _clause(text: str, version: str = V, cid: str = "C-1") -> dict[str, Clause]:
    return {cid: Clause(cid, "cbpr", version, "en", text, "", "change")}


def _d(**kw: object) -> CriteriaDraft:
    base = {"element_id": "pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm", "rule": "max_length", "value": "70", "conditional": False, "clause_id": "C-1"}
    base.update(kw)
    if "quote" not in base:
        base["quote"] = "The maximum length of the Debtor Town Name <TwnNm> in pacs.008 changes from 35 to 70 characters."
    return CriteriaDraft(criteria=[CriterionDraft(**base)])  # type: ignore[arg-type]


TEXT = "The maximum length of the Debtor Town Name <TwnNm> in pacs.008 changes from 35 to 70 characters."


@pytest.fixture()
def verifier(world: World) -> Verifier:
    return Verifier(world.catalog, default_glossary())


def test_correct_reading_stands(verifier: Verifier) -> None:
    out = verifier.verify(_d(), _clause(TEXT), V, "en")
    assert out.reasons == [] and out.criteria[0].rule.value == "70"


@pytest.mark.parametrize(
    "draft,clauses,why",
    [
        (_d(value="35"), _clause(TEXT), "changes it to 70"),
        (_d(), _clause(TEXT, version="2026"), "version 2026"),
        (_d(element_id="pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNmStrd"), _clause(TEXT), "not in the message catalogue"),
        (_d(element_id=other_party("pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm")), _clause(TEXT), "does not name this element"),
        (_d(quote="As amended, " + TEXT), _clause(TEXT), "quote is not in the clause"),
        (_d(rule="max_amount"), _clause(TEXT), "does not fit"),
        (_d(clause_id="C-9"), _clause(TEXT), "not among the retrieved"),
    ],
)
def test_reading_mistakes_go_to_a_person(verifier: Verifier, draft: CriteriaDraft, clauses: dict[str, Clause], why: str) -> None:
    out = verifier.verify(draft, clauses, V, "en")
    assert not out.criteria and any(why in r for r in out.reasons), out.reasons


def test_other_message_is_caught(verifier: Verifier) -> None:
    text = "The maximum length of the Unstructured Remittance Information <Ustrd> in pacs.009 changes from 140 to 35 characters."
    d = _d(element_id="pacs.008:CdtTrfTxInf/RmtInf/Ustrd", value="35", quote=text)
    out = verifier.verify(d, _clause(text), V, "en")
    assert any("does not name pacs.008" in r for r in out.reasons)


def test_dropped_condition_is_caught(verifier: Verifier) -> None:
    text = "From 22 November 2027, the Debtor Country <Ctry> in pacs.008 becomes mandatory when the Postal Address is present."
    d = _d(element_id="pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/Ctry", rule="mandatory", value=None, quote=text)
    assert any("condition" in r for r in verifier.verify(d, _clause(text), V, "en").reasons)


def test_swapped_codes_are_caught_by_the_catalogue_state(verifier: Verifier) -> None:
    text = "The code AC14 is added to the allowed values of the Return Reason Code <Cd> in pacs.004, and the code AC01 is removed."
    swapped = CriteriaDraft(
        criteria=[
            CriterionDraft(element_id="pacs.004:TxInf/RtrRsnInf/Rsn/Cd", rule="code_add", value="AC01", clause_id="C-1", quote=text),
            CriterionDraft(element_id="pacs.004:TxInf/RtrRsnInf/Rsn/Cd", rule="code_remove", value="AC14", clause_id="C-1", quote=text),
        ]
    )
    out = verifier.verify(swapped, _clause(text), V, "en")
    assert not out.criteria and any("already allowed" in r for r in out.reasons)


def test_omitted_party_is_caught_by_coverage(verifier: Verifier) -> None:
    text = "From 22 November 2027, the Debtor Post Code <PstCd> and the Creditor Post Code <PstCd> in pacs.008 become mandatory."
    d = _d(element_id="pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/PstCd", rule="mandatory", value=None, quote=text)
    out = verifier.verify(d, _clause(text), V, "en")
    assert any("'Creditor Post Code' is named but no criterion covers it" in r for r in out.reasons)


def test_longest_match_keeps_ultimate_debtor_apart(world: World) -> None:
    g = default_glossary()
    found = dict(g.find("From 22 November 2027, the Ultimate Debtor Name <Nm> in pacs.008 is no longer accepted.", "en"))
    assert "Ultimate Debtor Name" in found and "Debtor Name" not in found


def test_unsupported_language_is_never_guessed(verifier: Verifier) -> None:
    text = "O tamanho máximo do campo Cidade do pagador <TwnNm> da mensagem pacs.008 muda de 35 para 70 caracteres."
    out = verifier.verify(_d(quote=text), {"C-1": Clause("C-1", "pix", V, "pt", text, "", "change")}, V, "pt")
    assert not out.criteria and "language 'pt'" in out.reasons[0]


def test_spanish_reading(verifier: Verifier) -> None:
    text = "La longitud máxima del campo Localidad del deudor <TwnNm> del mensaje pacs.008 cambia de 35 a 70 caracteres."
    assert verifier.verify(_d(quote=text), {"C-1": Clause("C-1", "snce", V, "es", text, "", "change")}, V, "es").reasons == []
    out = verifier.verify(_d(quote=text, value="35"), {"C-1": Clause("C-1", "snce", V, "es", text, "", "change")}, V, "es")
    assert out.reasons
