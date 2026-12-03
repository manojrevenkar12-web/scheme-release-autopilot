"""Thin REST clients for the delivery tools the evidence comes from and the artifacts go to.

Jira (stories), Confluence (the evidence pack page), GitHub or Bitbucket (merged changes), Jenkins (builds), qTest (test
runs), SonarQube (quality gates) and ServiceNow (the change record). Each takes an httpx.Client so tests swap the
transport; none holds state beyond its base URL and token."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from ..platform.readiness import Change, ChangeRecord, QualityGate, TestRun
from ..platform.stories import StoryDraft


def _adf(text: str) -> dict[str, Any]:
    """Atlassian Document Format: one paragraph per line."""
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": line}]} if line else {"type": "paragraph"} for line in text.split("\n")],
    }


@dataclass
class Http:
    base_url: str
    token: str
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=30))
    auth: str = "Bearer"

    def _h(self) -> dict[str, str]:
        return {"Authorization": f"{self.auth} {self.token}", "Accept": "application/json"}

    def get(self, path: str, **params: Any) -> Any:
        r = self.client.get(self.base_url.rstrip("/") + path, params=params or None, headers=self._h())
        r.raise_for_status()
        return r.json()

    def post(self, path: str, body: dict[str, Any]) -> Any:
        r = self.client.post(self.base_url.rstrip("/") + path, json=body, headers=self._h())
        r.raise_for_status()
        return r.json()


@dataclass
class Jira:
    http: Http
    project: str

    def create_story(self, story: StoryDraft, epic: str | None = None) -> str:
        description = story.description + "\n\nAcceptance criteria:\n" + "\n".join(story.gherkin)
        fields: dict[str, Any] = {
            "project": {"key": self.project},
            "issuetype": {"name": "Story"},
            "summary": story.summary[:250],
            "description": _adf(description),
            "labels": story.labels,
        }
        if epic:
            fields["parent"] = {"key": epic}
        return str(self.http.post("/rest/api/3/issue", {"fields": fields})["key"])


@dataclass
class Confluence:
    http: Http
    space_id: str

    def publish(self, title: str, storage_html: str, parent_id: str | None = None) -> str:
        body: dict[str, Any] = {"spaceId": self.space_id, "status": "current", "title": title, "body": {"representation": "storage", "value": storage_html}}
        if parent_id:
            body["parentId"] = parent_id
        return str(self.http.post("/wiki/api/v2/pages", body)["id"])


@dataclass
class GitHub:
    http: Http
    repo: str  # owner/name
    branch: str = "main"

    def merged_changes(self, story_keys: dict[str, str], module_of_path: dict[str, str]) -> list[Change]:
        """Commits on the main branch whose message names a story key; the module comes from the files they touch."""
        out: list[Change] = []
        commits = self.http.get(f"/repos/{self.repo}/commits", sha=self.branch, per_page=100)
        for c in commits:
            msg = c["commit"]["message"]
            for key, item_id in story_keys.items():
                if key in msg:
                    detail = self.http.get(f"/repos/{self.repo}/commits/{c['sha']}")
                    modules = {module_of_path[f["filename"].split("/src/")[0]] for f in detail.get("files", []) if f["filename"].split("/src/")[0] in module_of_path}
                    out += [Change(item_id, m, c["sha"][:10], True) for m in sorted(modules)]
        return out


@dataclass
class Jenkins:
    http: Http

    def last_build_ok(self, job: str) -> bool:
        return self.http.get(f"/job/{job}/lastBuild/api/json").get("result") == "SUCCESS"


@dataclass
class SonarQube:
    http: Http

    def gates(self, modules: list[str]) -> list[QualityGate]:
        return [QualityGate(m, self.http.get("/api/qualitygates/project_status", projectKey=m)["projectStatus"]["status"] == "OK") for m in modules]


@dataclass
class QTest:
    http: Http
    project_id: int

    def runs(self, release_id: int, item_of_case: dict[str, tuple[str, str]]) -> list[TestRun]:
        """Test runs under a release; each test case name carries the scenario id it was generated from."""
        data = self.http.get(f"/api/v3/projects/{self.project_id}/test-runs", parentId=release_id, parentType="release")
        out: list[TestRun] = []
        for r in data.get("items", []):
            name = r.get("name", "")
            if name in item_of_case:
                item_id, module = item_of_case[name]
                status = ((r.get("latest_test_log") or {}).get("status") or {}).get("name", "")
                out.append(TestRun(item_id, module, name, status == "Passed"))
        return out


@dataclass
class ServiceNow:
    http: Http

    def change_record(self, number: str) -> ChangeRecord | None:
        rows = self.http.get("/api/now/table/change_request", sysparm_query=f"number={number}", sysparm_fields="number,approval,state").get("result", [])
        if not rows:
            return None
        return ChangeRecord(rows[0]["number"], rows[0].get("approval") == "approved")

    def open_change(self, short_description: str, description: str) -> str:
        return str(self.http.post("/api/now/table/change_request", {"short_description": short_description, "description": description, "type": "normal"})["result"]["number"])
