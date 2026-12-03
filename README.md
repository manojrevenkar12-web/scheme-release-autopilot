# scheme-release-autopilot

[![ci](https://github.com/manojrevenkar12-web/scheme-release-autopilot/actions/workflows/ci.yml/badge.svg)](https://github.com/manojrevenkar12-web/scheme-release-autopilot/actions/workflows/ci.yml)

**AI-assisted software delivery for a payments platform, from the moment a scheme release lands to the moment the
change board signs it off.**

Every year SWIFT, the EPC and national clearing houses such as Iberpay publish rulebook changes that every bank and
payment provider must ship by a fixed date: a field becomes mandatory, a length changes, a reason code is added or
withdrawn, a limit is raised. Today analysts read the rulebook, write stories and acceptance criteria, guess which
services are affected, testers write the scenarios, and someone assembles the evidence for the change board. It is
slow, and the defects that reach production are rarely misread rules: they are modules nobody changed and boundary
cases nobody tested.

For each change item, the autopilot:

1. **retrieves** the rulebook clause (BM25 over the release's clauses, filtered to its version);
2. has a **model draft** the acceptance criteria, each with the sentence it came from;
3. has **code verify** every criterion against that sentence: element, message, version, rule, value, codes,
   condition, coverage (ADR 0002). Anything unproven goes to a person with the reason;
4. reads the **impacted modules from the code**: who reads the element, directly or through a shared library (ADR 0003);
5. **generates** the Jira story with Gherkin, the positive, negative and boundary scenarios, and ISO 20022 test messages
   whose expected outcome comes from the release's own rule engine (ADR 0004);
6. **traces** each criterion in each module to a story, a merged change, a passing test run and a green quality gate,
   and **holds the release** until the chain is complete. Release notes list only what shipped (ADR 0005).

The same steps are exposed as **MCP tools and agent skills**, so they run inside Claude Code, Copilot or Cursor, and as
a **pipeline gate** (`sra readiness` exits 1 on hold).

![Console: a scheme release from change items to verified criteria, impact, scenarios and the readiness pack](docs/screenshots/console.png)

More views: [dark theme](docs/screenshots/console-dark.png), [phone](docs/screenshots/console-phone.png).

## Results

It is compared, on the same simulated luck, with analysts and testers working by hand, with a chat assistant under
light review, and with four versions of itself that each lose one safeguard. A held-out world was run once behind a lock.

<!-- results:start -->
**Development seeds 11, 12, 13: 219 change items (245 rule changes) across 9 scheme releases.** Same luck for every design: the same bugs, the same forgotten modules, the same regression catches.

| Per 100 change items | Defects reaching production (95% CI) | Items shipped with a defect | Wrong criteria reaching development | Person hours per item (95% CI) | Items late for development | Requirements traced end to end | Cost (hours + defects) |
|---|---|---|---|---|---|---|---|
| Analysts and testers by hand | 74.9 (58.0–93.6) | 37.9% | 2.7 | 9.1 (8.9–9.3) | 32% | 51% | €957,620 |
| Chat assistant, light review | 94.1 (76.3–113.7) | 53.9% | 5.5 | 2.5 (2.4–2.6) | 0% | 59% | €1,144,759 |
| **Scheme release autopilot** | 1.4 (0.0–4.1) | 0.5% | 0.0 | 1.3 (1.2–1.6) | 0% | 100% | €25,203 |

- **Quality:** 1.4 defects reach production per 100 change items, against 74.9 by hand (paired difference -92.7 to -56.2, 95% CI). A defect is one module handling one rule wrong.
- **Effort:** 1.3 person hours per change item instead of 9.1; 32% of items miss the 20-day analysis window by hand, 0% with the autopilot.
- **Evidence:** 100% of rule-module pairs carry a story, a merged change and a passing test, against 51% recorded by hand; release notes claim nothing that did not merge (3.9 such claims per release by hand).
- **Where people still work:** 16% of rule changes could not be proven from their quote and were written by a person.

**Gates** (set on these seeds before the held-out run):

| Gate | Value | Limit | |
|---|---|---|---|
| Escaped defects | 0.018 | <= 0.4 | pass |
| Person hours | 0.149 | <= 0.35 | pass |
| Wrong acceptance criteria reaching development | 0.0 | <= 1.5 | pass |
| Change items not ready for development in the window | 0.0 | <= 0.05 | pass |
| Release-note claims without a merged change | 0.0 | <= 0 | pass |
| Requirements traced end to end | 0.995 | >= 0.98 | pass |
| Criteria a person has to write | 0.159 | <= 0.25 | pass |

**What each safeguard buys** (development seeds):

| Design | Defects reaching production / 100 | Wrong criteria / 100 | Modules missed / 100 | Person hours per item | Release-note claims without a merged change, per release |
|---|---|---|---|---|---|
| Scheme release autopilot | 1.4 | 0.0 | 5.9 | 1.35 | 0.0 |
| Autopilot without verifying quotes | 47.0 | 8.7 | 26.5 | 0.87 | 0.0 |
| Autopilot, model guesses the impact | 71.7 | 0.0 | 170.8 | 1.02 | 0.0 |
| Autopilot, model writes the tests | 7.3 | 0.0 | 5.9 | 2.24 | 0.0 |
| Autopilot without the traceability gate | 6.8 | 0.0 | 5.9 | 1.29 | 0.0 |

**By rulebook language** (autopilot, development seeds):

| Language of the rulebook | Change items | Criteria verified from the quote | Criteria a person wrote | Defects reaching production / 100 | Person hours per item |
|---|---|---|---|---|---|
| English | 152 | 83% | 16% | 2.0 | 1.35 |
| Spanish | 67 | 84% | 16% | 0.0 | 1.34 |

**Held-out seeds 101, 102: 189 change items across 8 releases, run once** (`reports/heldout.lock`). A fourth scheme with a Portuguese rulebook the glossary does not cover (Pix), and English clauses that name elements in wording the glossary has never seen.

| Per 100 change items | Defects reaching production (95% CI) | Items shipped with a defect | Wrong criteria reaching development | Person hours per item (95% CI) | Items late for development | Requirements traced end to end | Cost (hours + defects) |
|---|---|---|---|---|---|---|---|
| Analysts and testers by hand | 96.3 (72.0–122.8) | 39.7% | 3.2 | 9.2 (9.0–9.5) | 30% | 51% | €1,215,500 |
| Chat assistant, light review | 106.9 (88.9–127.0) | 60.3% | 9.0 | 2.6 (2.5–2.7) | 0% | 54% | €1,299,347 |
| **Scheme release autopilot** | 10.1 (2.1–20.6) | 2.6% | 0.5 | 2.9 (2.6–3.2) | 0% | 98% | €139,540 |

| Gate | Value | Limit | |
|---|---|---|---|
| Escaped defects | 0.104 | <= 0.4 | pass |
| Person hours | 0.315 | <= 0.35 | pass |
| Wrong acceptance criteria reaching development | 0.529 | <= 1.5 | pass |
| Change items not ready for development in the window | 0.0 | <= 0.05 | pass |
| Release-note claims without a merged change | 0.0 | <= 0 | pass |
| Requirements traced end to end | 0.978 | >= 0.98 | **FAIL** |
| Criteria a person has to write | 0.437 | <= 0.25 | **FAIL** |

| Design | Defects reaching production / 100 | Wrong criteria / 100 | Modules missed / 100 | Person hours per item | Release-note claims without a merged change, per release |
|---|---|---|---|---|---|
| Scheme release autopilot | 10.1 | 0.5 | 11.6 | 2.91 | 0.0 |
| Autopilot without verifying quotes | 59.8 | 10.6 | 16.4 | 1.63 | 0.0 |
| Autopilot, model guesses the impact | 95.8 | 0.5 | 175.7 | 2.06 | 0.0 |
| Autopilot, model writes the tests | 15.3 | 0.5 | 11.6 | 3.84 | 0.0 |
| Autopilot without the traceability gate | 16.9 | 0.5 | 11.6 | 2.69 | 0.0 |

| Language of the rulebook | Change items | Criteria verified from the quote | Criteria a person wrote | Defects reaching production / 100 | Person hours per item |
|---|---|---|---|---|---|
| English | 99 | 63% | 35% | 10.1 | 2.64 |
| Spanish | 45 | 92% | 8% | 0.0 | 1.90 |
| Portuguese | 45 | 0% | 98% | 20.0 | 4.50 |

Held-out: 10.1 defects per 100 items against 96.3 by hand; 44% of rule changes went to a person.
<!-- results:end -->

## Reading the held-out run

The held-out world fails two of seven gates, and both failures are the platform refusing to guess.

- **People write more:** 44% of rule changes, against a gate of 25%. The Pix rulebook is in Portuguese and the glossary
  has no Portuguese terms, so nothing in it can be proven from a quote (0% verified, 98% written by a person). A quarter
  of the English clauses name elements in wording the glossary has never seen ("Town Name of the Debtor"), and those
  went to a person too. The fix is the first task in SKILLS.md (support a new language, extend the glossary), not a
  looser gate.
- **Traced end to end: 97.8%, against 98%.** The gap is criteria people wrote on the wrong party: the index then reads
  the impact of the wrong element.
- **What held:** defects reaching production fell to 10.1 per 100 items against 96.3 by hand; person hours were 31% of
  the manual effort; no item missed the analysis window; release notes claimed nothing that did not merge.
- **The safeguards matter more out of sample:** without the quote check, wrong criteria reach 10.6 per 100 items;
  with a model guessing the impact, 95.8 defects per 100 items reach production.

Every number above is from a simulation (see Limits). Every metric, per scheme and per design, is in [REPORT.md](REPORT.md).

## How a change item flows

```mermaid
flowchart LR
  R[Scheme release:<br/>change log + rulebook] --> Q[Retrieve the clause<br/>BM25, this version]
  Q --> D[Model drafts criteria<br/>with the quoted sentence]
  D --> V{Code verifies<br/>each criterion}
  V -->|proven| C[Verified criteria]
  V -->|not proven| P[Person writes it,<br/>with the reasons]
  P --> C
  C --> I[Impact from the code index<br/>readers + library importers]
  C --> T[Story, Gherkin, scenarios,<br/>ISO 20022 test messages]
  I --> G{Readiness: story, merged change,<br/>passing test, quality gate,<br/>approved change record}
  T --> G
  G -->|complete| N[Release notes +<br/>evidence pack]
  G -->|gap| H[Hold, with the gap]
```

## What is here

| Area | What it does | Where |
|---|---|---|
| **Retrieval** | BM25 over rulebook clauses, tokens that keep `<TwnNm>` tags and `pacs.008` message types, filtered to the release version | [retrieval.py](src/sra/platform/retrieval.py) |
| **Criteria** | Pydantic schema for a model's draft; nine checks against the quote; glossary in English and Spanish with longest-match terms, so *Ultimate Debtor Name* is never read as *Debtor Name* | [criteria.py](src/sra/platform/criteria.py), [glossary.py](src/sra/platform/glossary.py) |
| **Impact** | Parses Java sources for literal paths, `Paths` constants, runtime-built paths and library imports; impact is readers plus importers, runtime paths are flagged for review | [impact.py](src/sra/platform/impact.py) |
| **Tests** | Scenarios per rule kind, a rule engine for the release, ISO 20022 XML rendering and parsing | [testgen.py](src/sra/platform/testgen.py) |
| **Stories** | Jira story with source quotes, Gherkin and labels | [stories.py](src/sra/platform/stories.py) |
| **Readiness** | Traceability chain, gaps, verdict, release notes; Markdown and Confluence storage format | [readiness.py](src/sra/platform/readiness.py), [evidence.py](src/sra/connectors/evidence.py) |
| **Models** | Claude (Messages API, forced tool, prompt caching) or any OpenAI-compatible endpoint (OpenAI, Azure OpenAI, vLLM), one repair on a schema error | [readers.py](src/sra/platform/readers.py) |
| **Integrations** | Jira, Confluence, GitHub (or Bitbucket), Jenkins, SonarQube, qTest, ServiceNow REST clients, tested against their wire formats | [clients.py](src/sra/connectors/clients.py) |
| **Service** | FastAPI: plan a release, story, test messages, readiness, impact, and `/v1/verify` for criteria drafted by any model | [api.py](src/sra/service/api.py) |
| **Agents** | MCP server (`list_releases`, `plan_change`, `impact`, `story`, `readiness`) and three agent skills that use it | [mcp_server.py](src/sra/mcp_server.py), [skills/](skills) |
| **Pipeline** | `sra readiness <scheme>` as a gate; a Jenkins example and a GitHub Actions job | [ci/Jenkinsfile](ci/Jenkinsfile), [ci.yml](.github/workflows/ci.yml) |
| **Lab** | A season of releases per seed with hidden truth: rulebooks in three languages, a 24-module codebase with shared libraries, a model and people with stated error rates; seven designs on the same luck | [world/](src/sra/world), [sim/](src/sra/sim), [lab/](src/sra/lab), [world.yml](config/world.yml) |
| **Console** | React and TypeScript, theme tokens (light and dark), feature folders, Framer Motion, loading, error and empty states | [web/](web) |

## Run it

```bash
pip install -e ".[dev,mcp]"
pytest -q                                  # about 5 s
python -m sra.cli run dev                  # every design on the development seeds, about 2 s
python -m sra.cli gate dev && python -m sra.cli report
python -m sra.cli plan snce                # the autopilot on one release, item by item
python -m sra.cli readiness cbpr --markdown
python -m sra.cli serve                    # API on the demo world: http://127.0.0.1:8000/docs
python -m sra.mcp_server                   # MCP over stdio, for Claude Code or Cursor
cd web && npm ci && npm run dev            # the console
```

To use a real model, wrap a reader in `LLMDrafter` (see SKILLS.md); nothing else changes.

## Limits

- **Everything is simulated:** the rulebooks (templates in three languages), the codebase, the model's and people's
  error rates, hours and the delivery process. The numbers compare designs under those assumptions; they are not
  what a real bank or PSP would measure. Every assumption is in [world.yml](config/world.yml).
- **No real model produced these numbers.** The Claude and OpenAI-compatible readers are tested against a fake transport.
- **The integrations are tested against recorded wire formats,** not live Jira, Confluence, qTest, SonarQube or
  ServiceNow instances.
- **Rulebook clauses are one sentence each.** Real rulebooks have tables, cross-references and annexes; they would need
  a document parser in front of retrieval.
- **The rule engine is simplified:** six kinds of rule, message values as flat element paths, no XSD validation.
- **What a person writes is not verified by quote.** The autopilot's remaining wrong criteria come from there.
