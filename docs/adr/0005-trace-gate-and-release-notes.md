# 0005: A release is held until every criterion reaches a merged change and a passing test in every impacted module

## Status
Accepted.

## Context
A module in the plan can still be forgotten: the story is split, one service's change never merges. Checklists catch
some of that. Release notes written from tickets claim changes that never shipped.

## Decision
`platform/readiness.py` builds the chain story → merged change → test run → quality gate for every criterion and
module, needs an approved change record, and holds the release on any gap. Release notes list only complete chains.
The pack renders to Markdown and Confluence storage format, and `sra readiness` exits 1 on hold for pipelines.

## Consequences
- The `no_trace_gate` row shows the defects the gate stops; the gate's cost is the hours spent closing gaps.
