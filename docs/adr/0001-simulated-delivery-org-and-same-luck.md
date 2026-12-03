# 0001: A simulated delivery organisation with hidden truth, and the same luck for every design

## Status
Accepted.

## Context
Whether an AI accelerator helps a delivery team cannot be argued from demos. It needs a place where the right answer
is known: what each scheme change really requires, which modules really depend on each element, which bugs the team
really wrote. A real bank cannot hand that over, and its history has no counterfactual.

## Decision
- A world per seed: scheme rulebooks written from templates in English, Spanish and Portuguese, the platform's source
  code with three ways of referring to an element, people and a model with stated error rates (`config/world.yml`).
- Seven designs meet the same world. Every draw is keyed by the event (seed, item, rule, module), so a bug in a
  module is the same bug whichever design is running, and differences between designs come from the designs.
- Results are counts per 100 change items with bootstrap intervals over items.

## Consequences
- The numbers compare designs under these assumptions; they are not what a real platform would measure.
- Every assumption is a line in YAML that someone can change and rerun in seconds.
