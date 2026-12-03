"""The API and the MCP server expose the same desk."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from sra.mcp_server import build_server
from sra.service.api import create_app
from sra.service.desk import demo_desk


def test_api_plan_story_readiness_impact_verify() -> None:
    app = TestClient(create_app())
    rels = app.get("/v1/releases").json()
    assert {r["scheme"] for r in rels} == {"cbpr", "sctinst", "snce"}
    plan = app.post("/v1/releases/snce/plan").json()
    item = next(i for i in plan["items"] if i["criteria"])
    assert item["criteria"][0]["quote"] and item["modules"]
    story = app.get(f"/v1/releases/snce/items/{item['item']}/story").json()
    assert story["gherkin"][0].startswith("Scenario:") and story["scenarios"]
    msgs = app.get(f"/v1/releases/snce/items/{item['item']}/test-messages").json()
    assert msgs and msgs[0]["xml"].startswith("<Document")
    ready = app.get("/v1/releases/snce/readiness").json()
    assert ready["ready"] is True and "Release readiness" in ready["markdown"]
    assert app.get("/v1/impact", params={"element": "pacs.002:TxInfAndSts/TxSts"}).json()["certain"]
    assert app.get("/v1/impact", params={"element": "nope"}).status_code == 404
    assert app.post("/v1/releases/zzz/plan").status_code == 404
    text = "The maximum length of the Debtor Town Name <TwnNm> in pacs.008 changes from 35 to 70 characters."
    body = {
        "draft": {
            "criteria": [
                {
                    "element_id": "pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm",
                    "rule": "max_length",
                    "value": "35",
                    "conditional": False,
                    "clause_id": "C-1",
                    "quote": text,
                }
            ]
        },
        "clauses": [{"id": "C-1", "version": "2027", "text": text}],
        "version": "2027",
        "lang": "en",
    }
    out = app.post("/v1/verify", json=body).json()
    assert out["criteria"] == [] and "changes it to 70" in out["needs_person"][0]


def test_unmerged_module_holds_the_release() -> None:
    desk = demo_desk()
    plans = desk.plan_release("cbpr")
    item_id, plan = next((i, p) for i, p in plans.items() if p.modules)
    r = desk.readiness("cbpr", unmerged={(item_id, sorted(plan.modules)[0])})
    assert not r.ready and r.gaps[0].missing == "merged change"


def test_mcp_tools() -> None:
    server = build_server()

    async def go() -> tuple[set[str], str]:
        tools = {t.name for t in await server.list_tools()}
        res = await server.call_tool("impact", {"element": "pacs.002:TxInfAndSts/TxSts"})
        return tools, res.content[0].text

    tools, text = asyncio.run(go())
    assert {"list_releases", "plan_change", "impact", "story", "readiness"} <= tools
    assert "certain" in text
