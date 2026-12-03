# 0006: The held-out world runs once

## Status
Accepted.

## Context
Gates tuned until they pass prove nothing.

## Decision
Gates were fixed on development seeds 11, 12 and 13. The held-out world (seeds 101 and 102) adds a Portuguese rulebook
the glossary does not cover and English clauses in wording it has never seen. It ran once; `reports/heldout.lock`
records when and on which code, `sra run heldout` refuses a second run, and CI checks the lock has a single commit.

## Consequences
- A failed held-out gate is reported with its cause, not fixed by moving the limit. A fix is measured on new seeds.
