# SKILLS.md

Repeatable tasks in this repository. Agent skills for delivery teams (calling the MCP tools) are in `skills/`.

## Support a new rulebook language (for example Portuguese, for Pix)

1. Add the language to `glossary` in `config/platform.yml`: one entry per catalogue element, in the rulebook's own
   wording. Ask the scheme team for their translation list rather than translating.
2. Add `reading.<lang>` with the rule markers, the "from A to B" pattern and the condition words.
3. Run `pytest -q tests/test_criteria.py` and add a test like `test_spanish_reading` for the language.
4. The held-out world is locked; measure the change on new seeds (see below).

## Add a rule kind

1. Add it to `RuleKind` in `domain.py`, to `_KIND_OK` and the markers in `config/platform.yml`, to `scenarios`, and to
   `RuleEngine` and `scenarios()` in `platform/testgen.py`.
2. Add a clause template per language in `config/world.yml` if the simulation should produce it.

## Wire real tools

1. Replace `SimulatedDrafter` with `LLMDrafter(AnthropicReader(...))` or `LLMDrafter(OpenAICompatibleReader(...))`
   in `service/desk.py`; Azure OpenAI and vLLM speak the OpenAI-compatible API.
2. Load the release's clauses from the published rulebook (one `Clause` per numbered paragraph, with its version).
3. Point `CodeIndex` at the repository checkout: it reads `*.java` files. Extend `_READ` for other reference styles.
4. Build readiness inputs with `connectors/clients.py` (Jira stories, GitHub or Bitbucket commits, qTest runs, SonarQube
   gates, ServiceNow change) and publish `connectors/evidence.confluence_storage` to Confluence.

## Gate a pipeline on readiness

`sra readiness <scheme>` exits 1 on hold. `ci/Jenkinsfile` shows it as a stage before the deploy to production.

## Run new held-out seeds

1. Pick seeds never used (`config/seeds.yml`), move the old `reports/heldout.*` to `reports/archive/`.
2. Commit the gate limits first, then run `python -m sra.cli run heldout` once and commit the lock with the results.

## Regenerate reports and screenshots

```bash
python -m sra.cli report
cd web && npm run build && npx vite preview --port 4173 &  python scripts/screenshots.py
```
