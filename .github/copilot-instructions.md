# Copilot instructions

## Coordinated workflow

- **Command Center - Dean Nestor (project owner) and Microsoft 365 Copilot (Tracer):** Define architecture, strategy, scope, and development requirements. Assess technical options, review findings, and approve major decisions.
- **CoWork - Microsoft 365 Copilot CoWork Tasks:** Analyze large document sets, process historical archives, research and verify sources, prepare data and structured imports, and produce technical documentation and detailed reports.
- **GitHub Copilot (Git):** Implement, maintain, and debug software. Automate tests, develop schemas, validate imports, update technical documentation, and prepare pull requests.
- **OneDrive:** Preserve original documents, technical evidence, historical project records, and manufacturer references as the long-term source archive.

## Project scope

- Portal Foundation owns reusable, versioned data architecture, knowledge records, source relationships, and future portal infrastructure. Do not make it depend on Technician Portal.
- Technician Portal owns field-facing applications, calculators, diagnostics, and technician workflows. Keep both repositories independently maintainable. Changes to Technician Portal require separate authorization; do not modify external archives as part of this repository.
- Phase 1 uses static JSON, documented CSV templates, and manually reviewed imports only.
- Do not add a production backend, authentication, synchronization, AI retrieval, or deployment in this phase.
- Keep schemas and records suitable for later consumption by portals and integrations.

## Data and evidence

- Preserve historical identifiers and use stable IDs as primary keys; filenames are metadata, never identifiers.
- Preserve original extraction collection and numbering. Chat and CoWork numbering are separate and must not be merged or renumbered.
- Separate verified facts from assumptions. Represent unknown information as absent or `null`; never invent technical information or infer manufacturer specifications.
- Keep source classification, source inspection, and technical approval as distinct fields. Reading a source is not technical approval. Neither inspection nor technical approval grants publication approval.
- Require evidence, technical review, and explicit approval before treating historical findings, diagnoses, or hypotheses as confirmed guidance or field procedures.
- Preserve source references, source-document revisions, limitations, and relationships wherever available.

### Historical irrigation and pump systems

Future records may cover pump stations, hydraulic calculations, VFDs, PLCs, irrigation controllers, and decoder systems. For manufacturer references, equipment records, and troubleshooting cases, retain the manufacturer, exact model, variant, firmware, parameter references, historical observations, and verification status where known.

## Privacy and security

- This repository is public. Commit only synthetic, explicitly `PUBLIC` example data.
- Never commit customer records, private sharing links, customer GIS coordinates, financial quotations, proprietary manuals, credentials, private equipment configurations, or confidential SiteOne information.
- Do not treat UI hiding as authorization. Tenant isolation and authorization require a future backend.
- Before adding data or files, check that they are safe for a public repository.

## Changes and validation

1. Inspect the implementation, identify requirements, and determine what already works.
2. Plan a focused change. Preserve existing functionality, favor maintainable solutions, and obtain Command Center approval before expanding scope.
3. Implement only authorized changes on a development branch. Add appropriate regression tests and run applicable tests, including the test suite for schema changes and example records.
4. Document actual results, limitations, and unresolved issues. Report only changes made and tests executed; never claim unrun tests passed.
5. Prepare or update the pull request for review. Do not automatically merge or deploy.

- Import tools prepare a report only; they must not publish, overwrite, merge, or delete records automatically.
- Flag duplicate candidates for human review; never infer authority from a filename or newest revision.
- Keep dependencies minimal and document any additions.

## Command Center handoff

End every development assignment with this report for the primary Dean & Tracer conversation. Distinguish completed work from recommendations. Use `None`, `Not applicable`, or `Not run` with a reason as appropriate.

```text
COMMAND CENTER HANDOFF
PROJECT:
TASK:
BRANCH:
PULL REQUEST:
STATUS:
FILES CREATED:
FILES MODIFIED:
FILES DELETED:
IMPLEMENTATION SUMMARY:
TESTS EXECUTED:
TEST RESULTS:
SECURITY CONSIDERATIONS:
BREAKING CHANGES:
UNRESOLVED ISSUES:
DECISIONS REQUIRED:
RECOMMENDED NEXT STEP:
MERGE STATUS:
```
