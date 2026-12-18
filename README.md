# Portal Foundation

A reusable, independent data foundation for future technical, property, and organization-specific portals. It organizes source evidence, projects, equipment, findings, verification work, organizations, properties, and assets using stable identifiers and documented relationships.

**Phase 1 status:** Static JSON schemas, synthetic examples, spreadsheet-compatible CSV templates, and a local manual import validator. The OneDrive Master Archive has not been imported or synchronized.

**Phase 2 status:** In development. [The historical import workflow](docs/historical-import.md) covers private staging, resumable previews, and promotion rules. The Phase 2A private staging package was reviewed outside this repository; a 24-extraction pilot was validated privately. No historical records are stored in this repository or have been promoted.

## Preserved objectives

- Organize organizations, properties, and equipment; properties may have multiple assets/controllers.
- Prepare spreadsheet-compatible metadata and references to documents, images, and maps for structured use (direct binary upload is not part of Phase 1).
- Support future prompt-assisted portal specifications generated from reviewed structured records.
- Preview imports before acceptance; report schema issues, missing fields/references, and duplicate candidates.
- Design for future organization-specific access while keeping customer information out of this public repository.
- Explore Atlas GIS, manufacturer portals, cloud storage, and the Technician Portal as future integration points.

The Foundation remains independent of the Technician Portal. Future applications may consume approved reference data; no production backend, authentication, automatic synchronization, AI retrieval, or deployment is included.

## Quick start

```sh
python -m pip install -r requirements.txt
python imports/validators/validate_import.py data/examples
python -m unittest discover -s tests -v
```

The validator only creates a review report; it never publishes or changes records. See [the manual import workflow](docs/import-workflow.md) for JSON/CSV formats, local reference data, and review steps.

Private review allows restricted records locally and warns about publication safety. Public-export mode is separate and strict. It rejects records that are not explicitly `PUBLIC`, lack explicit publication approval, or contain recognizable private links, paths, credentials, or other sensitive content. Screening is pattern-based, and human review is still required before any public release.

## Repository guide

- [`schemas/`](schemas/): Draft 2020-12 schemas for the core data model and duplicate review groups.
- [`data/examples/`](data/examples/): synthetic, public-only example records.
- [`data/approved/`](data/approved/): reserved for publication-approved `PUBLIC` synthetic records organized by entity type; no customer data.
- [`imports/templates/`](imports/templates/): CSV templates usable in spreadsheet software.
- [`imports/validators/`](imports/validators/): local report-only import validation.
- [`docs/architecture.md`](docs/architecture.md): boundaries and versioning.
- [`docs/data-model.md`](docs/data-model.md): entities and relationships.
- [`docs/archive-mapping.md`](docs/archive-mapping.md): archive limitations and provisional mapping.
- [`docs/source-policy.md`](docs/source-policy.md): evidence and approval rules.
- [`docs/import-workflow.md`](docs/import-workflow.md): manual preparation and review.
- [`docs/historical-import.md`](docs/historical-import.md): private staging and promotion of historical records.
- [`docs/future-integrations.md`](docs/future-integrations.md): integration considerations.

## Security

This repository is public. Do not commit customer records, private cloud links, customer GIS coordinates, financial quotations, proprietary manuals, credentials, private equipment configurations, or confidential SiteOne information. Example records must be synthetic and classified `PUBLIC`. Classification labels do not enforce security; real authorization and tenant isolation are future backend requirements.
