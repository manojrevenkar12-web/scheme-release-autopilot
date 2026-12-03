# AGENTS.md

How this repository works, for people and coding agents alike.

## What it is

A delivery accelerator for a payments platform. When a scheme release lands (SWIFT CBPR+, EPC SCT Inst, Iberpay SNCE),
it turns each change item into verified acceptance criteria, reads the impacted modules from the code, generates the
test scenarios and test messages, traces every criterion to a story, a merged change and a passing test, and holds
the release until the chain is complete. It is measured in a simulated delivery organisation with hidden truth.

## Invariants

1. **The model reads; code decides.** A drafted criterion stands only if `platform/criteria.py` proves it from the
   sentence it quotes. Impact comes from `platform/impact.py`, which reads source files. Tests come from
   `platform/testgen.py`. Nothing a model writes reaches development without one of these checks.
2. **Unknown goes to a person, never to a guess.** A failed check becomes a reason on the item (`ItemPlan.unknown`),
   and a person writes those criteria.
3. **The platform never sees the truth.** `src/sra/platform` must not import `world`, `sim` or `lab`, and never reads
   `config/world.yml`. `ItemView` carries an id, a title, a language and a version, nothing else. `tests/test_lab.py`
   enforces this.
4. **Same luck for every design.** Every random draw is `rng.chance(seed, *key)` with a key that names the event, not
   the design, unless the event belongs to the design (its test plan, its review).
5. **Held-out runs once.** `reports/heldout.lock` is written by the only held-out run; CI checks it has one commit.
   Gates in `config/gates.yml` were set on the development seeds before that run.
6. **Reports are generated.** `REPORT.md`, the README block between `<!-- results:start -->` and
   `<!-- results:end -->`, and `web/public/data/report.json` come from `python -m sra.cli report`. CI fails on a hand edit.
7. **Settings live in config.** Rates, hours, glossary, reading rules, scenarios, gates: YAML, never constants in code.

## Layout

| Path | What |
|---|---|
| `src/sra/platform` | retrieval, glossary, criteria verification, code index, test generation, stories, readiness, readers |
| `src/sra/connectors` | Jira, Confluence, GitHub, Jenkins, SonarQube, qTest, ServiceNow clients; the evidence pack renderer |
| `src/sra/service` | the demo desk, the FastAPI app |
| `src/sra/mcp_server.py` | the skills as MCP tools |
| `src/sra/world` | rulebooks, codebase and simulated model and people (truth lives here) |
| `src/sra/sim`, `src/sra/lab` | delivery simulation, study, report, console snapshot |
| `config/` | catalogue (public), platform (what the platform knows), world (assumptions), designs, gates, seeds |
| `skills/` | agent skills that call the MCP tools |
| `web/` | the console (React, TypeScript, Framer Motion) |

## Commands

```bash
pip install -e ".[dev,mcp]"
ruff check . && ruff format --check . && mypy src && pytest -q
python -m sra.cli run dev && python -m sra.cli gate dev && python -m sra.cli report
cd web && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

## Conventions

- Plain sentences in docs and reports. Numbers from the simulation are labelled as simulated.
- Commits are small and say why.
- A new design goes in `config/designs.yml` and `sim/deliver.py`; a new gate in `config/gates.yml` only before a
  new held-out run.
