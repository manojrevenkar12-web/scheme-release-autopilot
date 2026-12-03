# 0004: Test scenarios and test messages are generated from verified criteria

## Status
Accepted.

## Context
Most implementation bugs in rule changes are off-by-one lengths and limits or a missing rejection. Hand-written and
model-written test plans skip boundary and negative cases often enough that those bugs reach production.

## Decision
Each rule kind declares the scenarios it needs (`config/platform.yml`). `platform/testgen.py` builds them as message
values on a valid base message, renders ISO 20022 XML, and computes each expected outcome with the release's own rule
engine, so a scenario cannot expect the opposite of its criterion.

## Consequences
- Every verified criterion gets positive, negative and, where it applies, boundary scenarios.
- A wrong criterion still produces consistent but wrong tests; that is why the criterion is verified first.
