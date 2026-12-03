"""The evidence pack: readiness verdict, traceability matrix and release notes rendered for Confluence (storage
format) and Markdown, from the same Readiness object."""

from __future__ import annotations

from html import escape

from ..platform.readiness import Readiness


def markdown(release: str, r: Readiness) -> str:
    lines = [f"# Release readiness: {release}", "", f"**Verdict:** {'ready' if r.ready else 'hold'}", ""]
    if r.reasons:
        lines += ["## Why it is on hold", "", *[f"- {x}" for x in r.reasons], ""]
    if r.gaps:
        lines += [
            "## Trace gaps",
            "",
            "| Change item | Module | Missing |",
            "|---|---|---|",
            *[f"| {g.item_id} | {g.module} | {g.missing} |" for g in r.gaps],
            "",
        ]
    lines += ["## Traceability", "", "| Change item | Criterion | Module | Story | Commit |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in r.traced]
    lines += ["", "## Release notes", "", *[f"- {n}" for n in r.notes], ""]
    return "\n".join(lines)


def confluence_storage(release: str, r: Readiness) -> str:
    def row(cells: list[str], tag: str = "td") -> str:
        return "<tr>" + "".join(f"<{tag}>{escape(c)}</{tag}>" for c in cells) + "</tr>"

    status = '<ac:structured-macro ac:name="status"><ac:parameter ac:name="colour">{c}</ac:parameter><ac:parameter ac:name="title">{t}</ac:parameter></ac:structured-macro>'
    parts = [
        f"<h1>Release readiness: {escape(release)}</h1>",
        "<p>" + status.format(c="Green" if r.ready else "Red", t="READY" if r.ready else "HOLD") + "</p>",
    ]
    if r.gaps:
        parts += [
            "<h2>Trace gaps</h2><table><tbody>",
            row(["Change item", "Module", "Missing"], "th"),
            *[row([g.item_id, g.module, g.missing]) for g in r.gaps],
            "</tbody></table>",
        ]
    parts += [
        "<h2>Traceability</h2><table><tbody>",
        row(["Change item", "Criterion", "Module", "Story", "Commit"], "th"),
        *[row(list(t)) for t in r.traced],
        "</tbody></table>",
    ]
    parts += ["<h2>Release notes</h2><ul>", *[f"<li>{escape(n)}</li>" for n in r.notes], "</ul>"]
    return "".join(parts)
