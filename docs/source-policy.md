# Source and verification policy

## Preserve source meaning

The normalized classification codes map to these original labels:

| Code | Original label |
| --- | --- |
| `VERIFIED_SOURCE` | VERIFIED SOURCE |
| `USER_REPORTED` | USER-REPORTED |
| `HISTORICAL_RECORD` | HISTORICAL RECORD |
| `WORKING_HYPOTHESIS` | WORKING HYPOTHESIS |
| `REQUIRES_MANUFACTURER_VERIFICATION` | REQUIRES MANUFACTURER VERIFICATION |
| `SUPERSEDED_VERSION` | SUPERSEDED VERSION |
| `DUPLICATE_REVIEW` | DUPLICATE REVIEW |
| `SOURCE_ARTIFACT_MISSING` | SOURCE ARTIFACT MISSING |
| `FUTURE_PROJECT` | FUTURE PROJECT |

Store the normalized value and canonical source-classification label in `verificationStatus`. When extraction-source wording includes a qualifier or an additional review label, retain its full original text separately in `verificationStatusText`. Do not collapse different classifications into a generic verified/unverified state or mistake a preserved label for technical approval.

## Inspection is not approval

Record source inspection with `sourceInspectionStatus` (`NOT_INSPECTED`, `LOCATED`, `CONTENT_INSPECTED`) and technical review independently with `technicalApprovalStatus` (`NOT_REVIEWED`, `APPROVED`, `REJECTED`, `NOT_APPLICABLE`). A document can be located or read while its technical claims remain unreviewed.

Do not infer approval from a source classification, document presence, or `contentInspected`. Preserve limitations and context. Historical diagnoses, reported values, calculations, and working hypotheses must retain their distinct finding types.

## References and unknowns

Retain source identifiers, exact filenames, provider, location, revision, model, variant, and firmware where available. A manufacturer reference should identify the applicable model/variant/firmware and exact document revision whenever known. Do not manufacture missing metadata, credentials, or replacement files.

## Public repository rule

Examples committed here must use synthetic content and `PUBLIC` access classifications. Never commit customer information, private OneDrive or cloud links, GIS coordinates, financial quotes, proprietary manuals, credentials, private equipment configurations, or confidential SiteOne information. A label does not protect data: do not commit anything that requires access restriction.

Before public publication, run the separate `public-export` validation mode. It requires explicit `PUBLIC` classification and explicit, non-conflicting publication approval on every candidate record. It also screens records for private links, local paths, credentials, restriction markers, coordinates, pricing, and network configuration. It is an eligibility report only and never publishes data. Automated screening cannot find every form of confidential information, and eligibility does not replace human security review. See [the import workflow](import-workflow.md#sensitive-content-screening).
