# Approved records

This directory is reserved for synthetic records approved for this public repository. Each record must:

- conform to its schema in `schemas/`;
- be explicitly `PUBLIC` and carry independent publication approval;
- pass `--mode public-export` with `publicExportEligible: true`, with references resolving within approved records;
- receive human release approval **before** pushing to any public branch, then be added through a pull request with Command Center approval.

Never put the private historical package or restricted records here, even after technical approval.

Use one folder per schema entity type, such as `extraction/`, `source-document/`, or `technical-finding/`. Start each filename with its entity type, or use a version 1 JSON envelope that declares the same `entityType`:

```text
data/approved/
  manufacturer/manufacturer-example.json
  technical-finding/technical-finding-example.csv
```

Check changes before committing:

```sh
python imports/validators/validate_import.py data/approved --mode public-export
python -m unittest discover -s tests
```

The test suite fails if this folder contains misplaced files or records that are ineligible for public export. See [the historical import workflow](../../docs/historical-import.md).
