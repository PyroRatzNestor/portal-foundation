# Historical import and private staging

Phase 2 prepares historical archive records for review and promotion. No historical records have been imported. The Phase 2A private staging package is reported to contain 174 historical records with restricted project metadata. It is stored in OneDrive and has not been supplied to, read by, or committed to this repository. Its format and schema conformance are unverified.

The schemas in `schemas/` remain the controlling data contracts. The existing report-only validator performs every automated check described here.

## Knowledge structure

Approved records belong in `data/approved/<entity-type>/`, where each folder name is a schema entity type. There is no separate `knowledge/` tree: it would duplicate `data/approved/` and need its own validation rules. Some proposed folders also combine several entity types. Folders are added with the first approved record because Git does not track empty folders.

| Proposed folder | Approved location | Notes |
| --- | --- | --- |
| `archive/` | `source-document/`, `duplicate-group/` | Metadata only. Original files stay in OneDrive. |
| `extractions/` | `extraction/` | Chat and CoWork numbering stay separate. |
| `manufacturers/` | `manufacturer/` | |
| `equipment/` | `equipment/` | Keep exact model, variant, and firmware. |
| `historical-cases/` | `project/`, `technical-finding/` | No case entity exists. Historical claims are not field procedures. |
| `relationships/` | `relationship/` | |
| `verification/` | `verification/` | |
| Not proposed | `organization/`, `property/`, `asset/` | Customer-specific; normally remain private. |

| Record state | Location | In this repository |
| --- | --- | --- |
| Original package | OneDrive | Never |
| Working copies, crosswalks, reports, and decisions | Private staging folder | Never |
| Approved restricted records | Private storage; destination not yet decided | Never |
| Publication-approved `PUBLIC` records | `data/approved/<entity-type>/` | Through a reviewed pull request |
| Synthetic examples | `data/examples/` | Yes |

## Private staging folder

Use a private folder outside every Git working tree. Do not stage inside this repository: tools can read ignored files, `git add -f` can commit them, and `git clean -x` can delete them.

```text
<staging-root>/
  original/    exact copy of the package as received; never edited
  manifests/   SHA-256 manifests of original/
  working/     schema-conforming JSON and CSV files for validation
  crosswalk/   project-name crosswalk under review
  reports/     validator preview reports
  decisions/   approval and promotion decisions
```

The OneDrive package remains the source of truth. `.gitignore` excludes common staging folders, report files, `*.private.json` and `*.private.csv` files, office and PDF files, archives, and credential files. These rules are only a safety net.

## Preview workflow

1. Record a manifest of `original/` before any other work:

   ```powershell
   $staging = 'D:\Private\PortalFoundationStaging'  # example; outside the repository
   $original = (Resolve-Path (Join-Path $staging 'original')).Path
   New-Item -ItemType Directory -Force (Join-Path $staging 'manifests') | Out-Null
   Get-ChildItem $original -Recurse -File | Get-FileHash -Algorithm SHA256 |
     ForEach-Object { [pscustomobject]@{ Path = $_.Path.Substring($original.Length + 1); SHA256 = $_.Hash } } |
     Sort-Object Path | Export-Csv (Join-Path $staging 'manifests\original-sha256.csv') -NoTypeInformation -Encoding UTF8
   ```

2. Prepare `working/` files without changing `original/`. Use entity-prefixed filenames such as `project-phase-2a.json` or a version 1 JSON envelope with `entityType`. Preserve original IDs, collections, labels, and revisions; leave unknown values blank. Do not use the synthetic `sample-` prefix. Save JSON as UTF-8 without a byte-order mark. Windows PowerShell 5.1 `-Encoding UTF8` adds one, and the validator rejects it as invalid JSON.
3. Run the preview from the repository root:

   ```powershell
   python imports/validators/validate_import.py "$staging\working" `
     --reference-data data/approved `
     --report "$staging\reports\preview-001.json"
   ```

   Validate `working/` rather than the staging root; the validator reads every JSON and CSV file recursively. Add `--reference-data` for any other private reference set.
4. Review errors, missing references, duplicate candidates, classification labels, and security warnings. Reports contain file paths and record IDs, so keep them private.
5. Confirm `original/` is unchanged. No output means the manifest matches:

   ```powershell
   $recorded = Import-Csv (Join-Path $staging 'manifests\original-sha256.csv')
   $current = Get-ChildItem $original -Recurse -File | Get-FileHash -Algorithm SHA256 |
     ForEach-Object { [pscustomobject]@{ Path = $_.Path.Substring($original.Length + 1); SHA256 = $_.Hash } }
   Compare-Object $recorded $current -Property Path, SHA256
   ```

6. Record review decisions in `decisions/`. Correct only `working/` files, then rerun the preview.

## Import capabilities

| Capability | Status | Mechanism |
| --- | --- | --- |
| JSON and CSV imports | Available | `validate_import.py` with entity-prefixed files or envelopes |
| Schema validation | Available | Draft 2020-12 entity schemas |
| Stable identifier checks | Available | ID pattern, duplicate IDs across inputs and references, filename IDs rejected |
| Relationship integrity | Available | Typed references resolved against inputs and `--reference-data` |
| Duplicate detection | Available for source documents | Hashes, filenames, and equal sizes flagged for review |
| Project-name crosswalk review | Proposed | Private crosswalk described below; no schema or validator support |
| Import preview reports | Available | `--report` into the private `reports/` folder |
| Explicit approval before promotion | Process defined | Promotion gate below |
| Preservation of original records | Process defined | Manifest checks; the validator never modifies inputs or overwrites them with reports |

## Project-name crosswalk

Historical records may use several names for one project. Before promotion, map each distinct source name to a stable project ID in `crosswalk/`. Crosswalks contain project and customer names, so they stay private. Proposed columns:

| Column | Meaning |
| --- | --- |
| `sourceProjectName` | Exact name as written in the source; never rewritten |
| `sourceRecordIds` | Records that use the name |
| `proposedProjectId` | Stable project ID, or blank when unmatched |
| `matchBasis` | Evidence for the match |
| `reviewStatus` | `PENDING_REVIEW`, `CONFIRMED`, `REJECTED`, or `NEEDS_SOURCE` |
| `reviewer`, `reviewDate`, `notes` | Review record |

Similar names are only candidates. Never merge projects or rewrite source names automatically. A crosswalk schema and validator support require Command Center approval.

## Promotion gate

A record leaves staging only when all of these apply:

1. The preview has no errors for the record, and its references resolve.
2. Its duplicate candidates and crosswalk entries have recorded review decisions.
3. Technical claims keep their evidence classifications. `CONFIRMED_FINDING` requires explicit technical approval, and historical findings never become field procedures automatically.
4. Restricted records go only to approved private storage.
5. A record for this public repository is explicitly `PUBLIC` and has independent publication approval. `--mode public-export` reports `publicExportEligible: true`, a person completes release review, and Command Center approves the pull request. References must resolve within approved public records; do not reference restricted record IDs.

The test suite rejects files in `data/approved/` that are misplaced or ineligible for public export.

## Conflicts and corrections

Never overwrite approved evidence. When staged and approved records disagree, keep both observations and their sources. Flag whether the difference is a revision or a contradiction, and recommend verification. The validator reports an input record whose ID matches reference data as a duplicate stable ID. Updates to approved records therefore need a reviewed revision workflow.

## Known limitations

- The Phase 2A package has not been inspected. It may need mapping before it matches the schemas.
- Duplicate candidates stay flagged after a reviewed duplicate group exists.
- Sensitive-content screening is pattern-based and does not replace human review.
- The destination for approved restricted records has not been decided.
