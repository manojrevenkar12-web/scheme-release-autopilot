# 0003: Impact analysis reads the code

## Status
Accepted.

## Context
Most defects in a scheme release are not misread rules but modules nobody changed: a shared address library used by
six services, a validator that reads every field of a message. Analysts know the direct readers well and the indirect
ones less well; a model knows neither.

## Decision
`platform/impact.py` parses each source file for the elements it reads (literal paths, constants from the shared
Paths class, prefixes completed at runtime) and the libraries it imports. Impact is the readers plus the importers of
readers. A path completed at runtime cannot be resolved, so every element under its prefix is a possible impact: it
enters the plan and costs a short review instead of a miss.

## Consequences
- On every development world the index finds every true dependency (`tests/test_world.py`).
- The `model_impact` row shows what guessing costs.
- Reflection, configuration files or generated code would need the index extended (SKILLS.md).
