"""The autopilot's skills as MCP tools, so a coding agent (Claude Code, Copilot, Cursor) can call them inside the
engineer's own workflow: python -m sra.mcp_server (stdio). Needs the optional `mcp` extra."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .connectors.evidence import markdown
from .service.desk import Desk, demo_desk


def build_server(desk: Desk | None = None) -> Any:
    from mcp.server import MCPServer

    d = desk or demo_desk()
    server = MCPServer("scheme-release-autopilot", instructions="Scheme release delivery skills: plan a change item, read impact from code, check release readiness.")

    @server.tool()
    def list_releases() -> list[dict[str, Any]]:
        """Scheme releases in this season, with their language and number of change items."""
        return d.releases()

    @server.tool()
    def plan_change(scheme: str, item_id: str) -> dict[str, Any]:
        """Verified acceptance criteria, impacted modules and anything a person must decide, for one change item."""
        p = d.plan_release(scheme)[item_id]
        return {
            "criteria": [{"rule": asdict(c.rule), "clause": c.clause_id, "quote": c.quote} for c in p.criteria],
            "needs_person": p.unknown,
            "modules": sorted(p.modules),
            "possible_modules": sorted(p.possible_modules),
        }

    @server.tool()
    def impact(element: str) -> dict[str, list[str]]:
        """Modules that read an element (catalogue id), directly or through a shared library, from the code index."""
        imp = d.index.impact(element)
        return {"certain": sorted(imp.certain), "possible": sorted(imp.possible)}

    @server.tool()
    def story(scheme: str, item_id: str) -> dict[str, Any]:
        """The Jira story for a change item: description with source quotes, Gherkin and generated scenarios."""
        s = d.story(scheme, item_id)
        return {"summary": s.summary, "description": s.description, "gherkin": s.gherkin, "scenarios": [asdict(x) for x in s.scenarios]}

    @server.tool()
    def readiness(scheme: str) -> dict[str, Any]:
        """Release readiness: verdict, trace gaps and the evidence pack in Markdown."""
        r = d.readiness(scheme)
        return {"ready": r.ready, "reasons": r.reasons, "gaps": [asdict(g) for g in r.gaps], "markdown": markdown(scheme, r)}

    return server


def main() -> None:
    build_server().run("stdio")


if __name__ == "__main__":
    main()
