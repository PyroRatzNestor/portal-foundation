# Data model

All records use stable string IDs, independent of filenames. Entity schemas allow optional and `null` values so incomplete source material can be recorded without invented values. Cross-entity ID arrays and the generic relationship entity support many-to-many links.

Every entity supports the shared `accessClassification` values `PUBLIC`, `INTERNAL`, `CUSTOMER_RESTRICTED`, and `CONFIDENTIAL`. Older JSON records and CSV files may omit this field for private review; leave it absent rather than setting it to `null`. Update older strict schemas before reading newly classified records. Committed examples must be synthetic and explicitly `PUBLIC`. This label does not grant [publication approval](import-workflow.md#publication-approval).

## Entities

| Entity | Purpose and key links |
| --- | --- |
| Extraction | Preserves a Chat or CoWork source identity, original extraction number, filename, and related extractions. Collection and number remain separate; they are never renumbered or merged. |
| Source document | Catalogs a source file and its location, revision, inspection state, access classification, and optional fingerprints. |
| Project | Groups historical work, findings, decisions, questions, extractions, documents, and equipment. |
| Manufacturer | Stores manufacturer identity, product families, and documentation references. |
| Equipment | Links a model, variant, and firmware to a manufacturer, sources, and projects. |
| Technical finding | Separates observations, measurements, calculations, manufacturer references, historical claims, hypotheses, and confirmed findings. |
| Verification issue | Records missing information and recommended verification without implying resolution. |
| Organization | Groups properties and carries an access classification. |
| Property | Belongs to an organization and groups assets and map references. |
| Asset | Connects a property to equipment; a property can have multiple assets/controllers. |
| Relationship | Represents typed links between entity records, with evidence and verification status. |
| Duplicate group | Tracks candidate documents and human-reviewed duplicate/revision decisions. This supporting entity is defined in `duplicate-group.schema.json`. |

## Original wording

Extraction records may use optional `sourceConversationCountText` and `verificationStatusText` fields when the source contains wording that the normalized count or verification fields cannot express. Keep `sourceConversationCount` null unless the source provides a numeric count. `verificationStatusText` preserves the full source wording, including qualifiers or multiple labels; it does not change `sourceClassification`, `sourceClassificationLabel`, inspection state, or approval. Keep evidence for each recovered value in the private reconciliation report and decision log. Other entities do not yet have general-purpose verbatim metadata fields.

## Evidence and approval

`verificationStatus.sourceClassification` is the normalized evidence label; `sourceClassificationLabel` holds its canonical label. Where a source's full label contains qualifiers or additional review labels, preserve it separately in `verificationStatusText`; do not change the normalized status. `sourceInspectionStatus` tracks whether a source is uninspected, merely located, or content-inspected. `technicalApprovalStatus` is independent and must be explicitly reviewed. A located or read source never implies technical approval.

Finding type and verification status answer different questions: `findingType` describes the kind of claim, while technical approval records review state. A `CONFIRMED_FINDING` requires explicit `APPROVED` technical status; source inspection alone cannot establish confirmation. Historical claims and hypotheses must not be presented as confirmed troubleshooting guidance.

Manufacturer references should include the exact equipment model, variant, firmware, and document revision whenever known. Unknown details remain absent or `null`.

## Extraction relationship views

`relatedExtractionIds` stores only source-recorded directed links. The validator report's `derivedNavigation.relatedExtractionIds` provides inbound navigation and identifies one-way links without changing those arrays or creating historical relationship claims. Treat every entry in this report section as derived navigation, not source evidence.
