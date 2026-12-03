# 0002: Acceptance criteria are verified against the sentence the model quotes

## Status
Accepted.

## Context
A model reading a rulebook makes predictable mistakes: the old number of a "from A to B" change, the previous
version's clause, the same element in another message, the other party, a dropped condition, add and remove codes
swapped, an omitted rule, an invented path. A wrong criterion is built and tested wrongly, so tests do not catch it.

## Decision
A criterion stands only if code proves it from its quote (`platform/criteria.py`): the element exists; the clause
was retrieved and belongs to the release version; the quote is in it word for word; the quote names the message and
the element (glossary, longest match first); the rule's marker is there and fits the element's kind; the value is the
"to" side of a change; an added code is new and a removed one exists today; a condition is read when the clause has
one; and every element and code the clause names is covered. Anything else goes to a person with the reason.

## Consequences
- Without the check, wrong criteria reaching development rise from the autopilot's level to the
  `no_quote_check` row in the README, and defects with them.
- A language without a glossary cannot be verified, so its items go to people. The held-out Portuguese rulebook tests
  exactly that.
- What a person writes is not verified by the quote check; that is where the autopilot's remaining wrong criteria come
  from.
