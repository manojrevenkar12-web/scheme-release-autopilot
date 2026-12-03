---
name: scheme-change-to-stories
description: Turn a payment scheme change item (SWIFT CBPR+, EPC, Iberpay) into a Jira story with verified acceptance criteria, impacted modules and generated test scenarios. Use when a scheme release lands or an engineer asks what a change request means for our code.
---

# Scheme change to stories

Use the `scheme-release-autopilot` MCP server.

1. `list_releases` to find the scheme and version. `plan_change(scheme, item_id)` for the item.
2. If `needs_person` is not empty, stop and show the reasons to the engineer. Do not fill a criterion yourself: a
   person writes it, and you may help them read the quoted clause.
3. Otherwise call `story(scheme, item_id)` and create the Jira story from its summary, description and Gherkin. Keep
   the source quotes in the description; reviewers check every line against them.
4. Attach the generated scenarios to the story's test plan (qTest), one test case per scenario id.
5. Never edit a criterion's value, element or condition. If it looks wrong, raise it on the story with the quote.
