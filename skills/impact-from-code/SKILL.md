---
name: impact-from-code
description: Find every module that reads a payment message element (directly or through a shared library) before changing it. Use before estimating, splitting stories or reviewing a change that touches pacs.008, pacs.002, pacs.004 or camt.056 fields.
---

# Impact from code

1. Call `impact(element)` with the catalogue id, for example `pacs.008:CdtTrfTxInf/Dbtr/PstlAdr/TwnNm`.
2. `certain` modules read the element or import a library that does: each needs a change and a test.
3. `possible` modules build the path at runtime: open the file, confirm, and either add them or note why not.
4. Put every certain module on the story; the release will not pass readiness without a merged change in each.
