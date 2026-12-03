"""Readers and connectors speak the real wire formats; tests replace only the transport."""

from __future__ import annotations

import json
from typing import Any

import httpx

from sra.connectors.clients import Confluence, GitHub, Http, Jira, QTest, ServiceNow, SonarQube
from sra.domain import Clause
from sra.platform.readers import AnthropicReader, DraftContext, LLMDrafter, OpenAICompatibleReader
from sra.platform.stories import StoryDraft

CTX = DraftContext("x", "CR-1: Debtor Town Name <TwnNm> in pacs.008", "en", "2027", [Clause("C-1", "cbpr", "2027", "en", "text", "pacs.008", "change")])
GOOD = {"criteria": [{"element_id": "pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm", "rule": "mandatory", "value": None, "conditional": False, "clause_id": "C-1", "quote": "text"}]}


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_anthropic_forced_tool_and_cache() -> None:
    seen: list[dict[str, Any]] = []

    def h(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append(body)
        assert req.headers["x-api-key"] == "k" and body["tool_choice"] == {"type": "tool", "name": "submit_criteria"}
        assert body["system"][0]["cache_control"] == {"type": "ephemeral"}
        return httpx.Response(200, json={"content": [{"type": "tool_use", "input": GOOD}], "usage": {"input_tokens": 900, "output_tokens": 80}})

    d = LLMDrafter(AnthropicReader("k", "claude-x", client=_client(h)))
    out = d.draft(CTX)
    assert out is not None and out.criteria[0].rule == "mandatory" and d.tokens_in == 900
    assert "CR-1: Debtor Town Name" in seen[0]["messages"][0]["content"]


def test_openai_compatible_repairs_once_then_gives_up() -> None:
    calls = {"n": 0}

    def h(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        body = json.loads(req.content)
        assert body["response_format"]["type"] == "json_schema"
        if calls["n"] == 2:
            assert "did not match the schema" in body["messages"][1]["content"]
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"criteria": "nope"}'}}], "usage": {}})

    d = LLMDrafter(OpenAICompatibleReader("k", "m", base_url="https://llm.internal/v1", client=_client(h)), max_repairs=1)
    assert d.draft(CTX) is None and calls["n"] == 2


def test_jira_story_in_adf() -> None:
    def h(req: httpx.Request) -> httpx.Response:
        f = json.loads(req.content)["fields"]
        assert req.url.path == "/rest/api/3/issue" and f["project"]["key"] == "PAY" and f["description"]["type"] == "doc"
        assert "Scenario: TwnNm mandatory" in json.dumps(f["description"]) and f["labels"] == ["cbpr", "scheme-release"]
        return httpx.Response(201, json={"key": "PAY-7"})

    s = StoryDraft("CR-1", "desc", ["Scenario: TwnNm mandatory"], [], ["cbpr", "scheme-release"])
    assert Jira(Http("https://getnet.atlassian.net", "t", _client(h)), "PAY").create_story(s) == "PAY-7"


def test_confluence_sonar_servicenow_qtest_github() -> None:
    def h(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if p == "/wiki/api/v2/pages":
            assert json.loads(req.content)["body"]["representation"] == "storage"
            return httpx.Response(200, json={"id": "4242"})
        if p == "/api/qualitygates/project_status":
            return httpx.Response(200, json={"projectStatus": {"status": "OK" if req.url.params["projectKey"] == "fees" else "ERROR"}})
        if p == "/api/now/table/change_request":
            return httpx.Response(200, json={"result": [{"number": "CHG1", "approval": "approved", "state": "-1"}]})
        if p.endswith("/test-runs"):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {"name": "s1", "latest_test_log": {"status": {"name": "Passed"}}},
                        {"name": "s2", "latest_test_log": {"status": {"name": "Failed"}}},
                    ]
                },
            )
        if p == "/repos/getnet/platforms/commits":
            return httpx.Response(200, json=[{"sha": "abcdef123456", "commit": {"message": "PAY-7 TwnNm mandatory"}}, {"sha": "999", "commit": {"message": "chore"}}])
        if p == "/repos/getnet/platforms/commits/abcdef123456":
            return httpx.Response(200, json={"files": [{"filename": "sct-inst-gateway/inst-validator/src/main/java/X.java"}]})
        return httpx.Response(404)

    c = _client(h)
    assert Confluence(Http("https://x", "t", c), "SP").publish("Readiness", "<p/>") == "4242"
    assert [g.passed for g in SonarQube(Http("https://x", "t", c)).gates(["fees", "fx-quote"])] == [True, False]
    rec = ServiceNow(Http("https://x", "t", c, auth="Basic")).change_record("CHG1")
    assert rec is not None and rec.approved
    runs = QTest(Http("https://x", "t", c), 1).runs(9, {"s1": ("a", "m1"), "s2": ("a", "m2")})
    assert [(r.module, r.passed) for r in runs] == [("m1", True), ("m2", False)]
    ch = GitHub(Http("https://x", "t", c), "getnet/platforms").merged_changes({"PAY-7": "item-1"}, {"sct-inst-gateway/inst-validator": "inst-validator"})
    assert [(x.item_id, x.module, x.merged) for x in ch] == [("item-1", "inst-validator", True)]
