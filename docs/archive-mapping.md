# Historical archive mapping

## Import boundary

The OneDrive Master Archive has not been supplied, imported, or synchronized. The Phase 2A private staging package and its mapping/readiness deliverables were supplied separately and reviewed under authorization. Its 24 extraction records have been validated in a private pilot; the remaining records have not been imported or promoted. No historical records are in this repository. Do not create records from inventory figures or relationship examples alone.

Phase 2A is reported to have produced a private staging package of 174 historical records with restricted project metadata. Its original remains in OneDrive; a copy was supplied separately for the authorized private pilot. The reported total is historical context, not a verified inventory. See [the historical import workflow](historical-import.md).

The archive's reported inventory figures are historical snapshot counts, not live application totals:

| Inventory item | Historical count |
| --- | ---: |
| Original Copilot Chat extractions | 17 |
| CoWork extractions | 7 |
| Unique extraction documents | 24 |
| Additional numbered extraction copies | 2 |
| Related source files | 799 |
| Cross-referenced projects | 18 |
| Technical reference entries | 34 |
| Duplicate-candidate comparisons | 188 |
| Open verification items | 25 |
| Future projects | 10 |

These are context from the supplied project brief, not an imported or verified inventory.

## Identity preservation

When source files are provided and reviewed, preserve each original ID and collection exactly. Chat IDs such as `CHAT-002`, `CHAT-009`, and `CHAT-077` belong to a numbering system separate from CoWork IDs such as `COW-001` and `COW-007`. Do not renumber, merge, or infer missing entries. Store exact filenames as metadata, never as primary keys.

## Relationship mapping

The archive brief names historical project-to-extraction links as examples of the relationships the model must support. Those named customer/project records are intentionally not reproduced in this public repository. Synthetic records in `data/examples/` demonstrate equivalent many-to-many relationships using clearly synthetic IDs and project names. Real archive relationships should only be loaded from source material after review in an appropriately private system.

## Suggested mapping

- Extraction Register → `EXTRACTION`, retaining collection, original number, exact filename, source location, and classification.
- Project Cross-References → `PROJECT` plus typed `RELATIONSHIP` records; retain source-provided IDs.
- Technical Reference Index → `TECHNICAL_FINDING` and/or `EQUIPMENT`, with source document and model/revision links when supported by evidence.
- Source Document Register → `SOURCE_DOCUMENT`, retaining exact filename, provider/location, revision, content inspection state, and access classification.
- Duplicate Review → `duplicate-group` records; record comparison evidence and disposition without auto-merging or deleting.
- Outstanding Verification → `VERIFICATION_ISSUE`; resolution requires recorded evidence and review.
- Future Projects → project/planning records clearly marked `FUTURE_PROJECT`, not live work.
- Master Dashboard → source for historical summary figures only; retain their snapshot context and do not treat them as live totals.
- Archive Search Guide → informs future search and navigation documentation; it is not itself a technical source record.

This mapping is provisional until the workbook and supporting files can be inspected.
