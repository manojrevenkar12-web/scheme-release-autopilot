"""HTTP API over the desk: plan a release, read a story, its test messages and the release's evidence pack, check
an element's impact, or verify criteria drafted by any model against the clause they quote."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ..connectors.evidence import markdown
from ..domain import Clause, CriteriaDraft
from ..platform.criteria import Verifier
from ..platform.glossary import default_glossary
from .desk import Desk, demo_desk


class VerifyRequest(BaseModel):
    draft: CriteriaDraft
    clauses: list[dict[str, str]]  # id, version, lang, text
    version: str
    lang: str


def create_app(desk: Desk | None = None) -> FastAPI:
    d = desk or demo_desk()
    app = FastAPI(title="scheme-release-autopilot", version="1.0.0")

    def _plan_json(item_id: str) -> dict[str, Any]:
        p = d.plans[item_id]
        return {
            "item": item_id,
            "criteria": [{"rule": asdict(c.rule), "clause": c.clause_id, "quote": c.quote, "source": c.source} for c in p.criteria],
            "needs_person": p.unknown,
            "modules": sorted(p.modules),
            "possible_modules": sorted(p.possible_modules),
        }

    @app.get("/v1/releases")
    def releases() -> list[dict[str, Any]]:
        return d.releases()

    @app.post("/v1/releases/{scheme}/plan")
    def plan(scheme: str) -> dict[str, Any]:
        try:
            plans = d.plan_release(scheme)
        except KeyError:
            raise HTTPException(404, f"no release for scheme {scheme}") from None
        items = [_plan_json(i) for i in plans]
        return {"scheme": scheme, "items": items, "needs_person": sum(1 for i in items if i["needs_person"])}

    @app.get("/v1/releases/{scheme}/items/{item_id}/story")
    def story(scheme: str, item_id: str) -> dict[str, Any]:
        try:
            s = d.story(scheme, item_id)
        except (KeyError, StopIteration):
            raise HTTPException(404, "unknown release or item") from None
        return {"summary": s.summary, "description": s.description, "gherkin": s.gherkin, "labels": s.labels, "scenarios": [asdict(x) for x in s.scenarios]}

    @app.get("/v1/releases/{scheme}/items/{item_id}/test-messages")
    def test_messages(scheme: str, item_id: str) -> list[dict[str, str]]:
        try:
            return d.test_messages(scheme, item_id)
        except KeyError:
            raise HTTPException(404, "unknown release or item") from None

    @app.get("/v1/releases/{scheme}/readiness")
    def readiness(scheme: str) -> dict[str, Any]:
        try:
            r = d.readiness(scheme)
        except KeyError:
            raise HTTPException(404, f"no release for scheme {scheme}") from None
        return {
            "ready": r.ready,
            "reasons": r.reasons,
            "gaps": [asdict(g) for g in r.gaps],
            "traced": len(r.traced),
            "notes": r.notes,
            "markdown": markdown(scheme, r),
        }

    @app.get("/v1/impact")
    def impact(element: str) -> dict[str, Any]:
        if element not in d.world.catalog:
            raise HTTPException(404, f"{element} is not in the message catalogue")
        imp = d.index.impact(element)
        return {"element": element, "certain": sorted(imp.certain), "possible": sorted(imp.possible)}

    @app.post("/v1/verify")
    def verify(req: VerifyRequest) -> dict[str, Any]:
        clauses = {c["id"]: Clause(c["id"], "", c["version"], c.get("lang", req.lang), c["text"], "", "") for c in req.clauses}
        v = Verifier(d.world.catalog, default_glossary()).verify(req.draft, clauses, req.version, req.lang)
        return {"criteria": [{"rule": asdict(c.rule), "clause": c.clause_id, "quote": c.quote} for c in v.criteria], "needs_person": v.reasons}

    return app
