# Copilot instructions

## Project scope

- Portal Foundation is an independent, versioned data foundation; do not make it depend on the Technician Portal.
- Phase 1 uses static JSON, documented CSV templates, and manually reviewed imports only.
- Do not add a production backend, authentication, synchronization, AI retrieval, or deployment in this phase.
- Keep schemas and records suitable for later consumption by portals and integrations.

## Data and evidence

- Use stable IDs as primary keys; filenames are metadata, never identifiers.
- Preserve original extraction collection and numbering. Chat and CoWork numbering are separate and must not be merged or renumbered.
- Represent unknown information as absent or `null`; never invent replacement values.
- Keep source classification, source inspection, and technical approval as distinct fields. Reading a source is not technical approval.
- Do not promote historical diagnoses or hypotheses to confirmed guidance without evidence and review.
- Preserve source references, revisions, limitations, and relationships wherever available.

## Privacy and security

- This repository is public. Commit only synthetic, explicitly `PUBLIC` example data.
- Never commit customer records, private sharing links, customer GIS coordinates, financial quotations, proprietary manuals, credentials, private equipment configurations, or confidential SiteOne information.
- Do not treat UI hiding as authorization. Tenant isolation and authorization require a future backend.
- Before adding data or files, check that they are safe for a public repository.

## Changes and validation

- Validate schema changes and example records with the test suite.
- Import tools prepare a report only; they must not publish, overwrite, merge, or delete records automatically.
- Flag duplicate candidates for human review; never infer authority from a filename or newest revision.
- Keep dependencies minimal and document any additions.
- Do not modify the Technician Portal or external archives as part of this repository.
