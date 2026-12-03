---
name: release-readiness
description: Check whether a scheme release can go to production, and produce the evidence pack for the change board. Use before a CAB, a go/no-go, or when asked whether a release is ready.
---

# Release readiness

1. Call `readiness(scheme)`.
2. If `ready` is false, list the gaps grouped by what is missing (story, merged change, test run, passing test,
   quality gate) with the owner of each module, and the reasons (for example no approved change record).
3. If ready, publish the `markdown` evidence pack (or its Confluence version) and link it on the ServiceNow change.
4. Release notes come only from the pack. Do not add items to them by hand.
