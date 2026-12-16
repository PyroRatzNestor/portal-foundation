# Architecture

## Phase 1 boundary

Portal Foundation is an independent, static data foundation. The initial implementation consists of versioned JSON records, JSON Schema contracts, CSV templates, and a local import-preparation command. It does not depend on or modify the Technician Portal.

The Technician Portal, property portals, and other future consumers may read approved records later. They are consumers, not owners of this repository's model. No application server, database, authentication, synchronization, AI retrieval, or public deployment is part of Phase 1.

## Data flow

1. Prepare JSON or CSV metadata records locally using the documented schemas and templates. Restricted historical packages stay in a [private staging folder](historical-import.md) outside this repository. This phase does not ingest spreadsheet workbooks, documents, images, or GIS data binaries directly.
2. Run the validator to produce schema, relationship, missing-information, duplicate-review, and sensitive-content screening findings.
3. Have a person review the report, resolve issues, and approve changes.
4. Only after release approval, propose eligible synthetic records for `data/approved/<entity-type>/` through a reviewed pull request. Restricted records stay outside this repository.

The validator never accepts, publishes, merges, overwrites, or deletes records. `data/examples/` contains synthetic examples only. `data/approved/` is reserved for records explicitly approved for inclusion; keep customer data outside this public repository.

## Repository map

- `schemas/`: versioned Draft 2020-12 contracts for the data entities.
- `data/examples/`: fictional records that exercise the model.
- `data/approved/`: reserved for publication-approved `PUBLIC` synthetic records organized by entity type; no real customer data belongs in this public repository.
- `imports/templates/`: CSV templates that can be opened in spreadsheet software.
- `imports/validators/`: local, report-only import preparation command.
- `src/library/`: validation and relationship-integrity logic.
- `tests/`: automated tests for schemas, examples, and import behavior.
- `docs/`: data, evidence, archive, and future integration decisions.

## Format versioning

JSON batch imports may use an envelope:

```json
{
  "formatVersion": "1.0",
  "entityType": "project",
  "records": []
}
```

`formatVersion` is `major.minor`; entity schemas are selected by `entityType`. A bare record or array of records is also supported when the filename starts with the entity name. Changes that break record meaning or structure require a major version; compatible optional additions may use a minor version. Schema changes must be reviewed together with examples, tests, and migration notes.

## Security boundary

This repository is public. Public examples must be synthetic and classified `PUBLIC`. A classification field is metadata, not an access-control mechanism. Do not commit any non-public customer material here. Real authorization, tenant separation, audit logging, and secure storage require a future backend and security design.
