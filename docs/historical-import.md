# Historical import and private staging

Phase 2 prepares historical archive records for review and promotion. No historical records have been imported. The Phase 2A private staging package is reported to contain 174 historical records with restricted project metadata. It is stored in OneDrive and has not been supplied to, read by, or committed to this repository. Its format and schema conformance are unverified.

The contracts in [`schemas/`](../schemas/) govern working records. Use the [existing validator](import-workflow.md) for previews, not for acceptance or publication. Do not access or process a restricted package without Dean's explicit authorization.

## Knowledge structure

Use the same entity names for private working files and the [reserved public layout](../data/approved/README.md). A parallel `knowledge/` tree would create two places to maintain the same records. Organize by schema rather than topic; create a public entity folder only with its first eligible synthetic record. The validator infers type from the filename or JSON envelope, not from the folder.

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
| Publication-approved `PUBLIC` synthetic records | `data/approved/<entity-type>/` | Through a reviewed pull request |
| Synthetic examples | `data/examples/` | Yes |

## Private staging folder

Use a new access-restricted folder outside every Git working tree for each package revision. Keep originals read-only. Do not use links into the repository. Ignore rules do not protect data from local tools, forced commits or cleanup commands.

```text
<staging-root>/
  original/    exact copy of the package as received; never edited
  manifests/   SHA-256 manifests of original/
  working/     schema-conforming JSON and CSV files for validation
  crosswalk/   project-name crosswalk under review
  reports/     validator preview reports
  decisions/   approval and promotion decisions
```

OneDrive remains the source archive. `.gitignore` covers common staging, crosswalk and report folders, `*.private.json`, `*.private.csv`, `*.report.json` and common document and archive formats. It is only a safety net, not access control.

## Preview workflow

Run these steps in one private PowerShell session from the repository root, with the [Phase 1 prerequisites](../README.md#quick-start). For a rehearsal, use only synthetic files in a separate temporary staging folder.

1. Record a manifest of `original/` once per package. Stop on any read or hashing failure. Do not regenerate the baseline to resolve a mismatch.

   ```powershell
   $ErrorActionPreference = 'Stop'
   $staging = 'D:\Private\private-staging\batch-001'  # replace with your external folder
   $original = (Resolve-Path -LiteralPath "$staging\original").Path
   $manifest = "$staging\manifests\original-sha256.csv"
   New-Item -ItemType Directory -Force "$staging\manifests" | Out-Null
   function Get-OriginalManifest {
     $files = @(Get-ChildItem -LiteralPath $original -Recurse -File -Force)
     if (!$files.Count) { throw 'No original files found.' }
     foreach ($file in $files) {
       $hash = Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256
       [pscustomobject]@{ Path = $file.FullName.Substring($original.Length + 1); SHA256 = $hash.Hash }
     }
   }
   $baseline = Get-OriginalManifest
   $baseline | Sort-Object Path | Export-Csv -LiteralPath $manifest -NoClobber -NoTypeInformation -Encoding UTF8
   ```

2. Prepare only JSON and CSV metadata in `working/`, never in `original/`. Use filenames such as `project-batch.json` or `extraction-batch.csv`, or a version 1 JSON envelope with `entityType`. Use the [CSV templates](../imports/templates/) and save JSON as UTF-8 **without** a byte-order mark (Windows PowerShell 5.1 `-Encoding UTF8` adds one). Preserve source IDs, separate `CHAT-` and `COW-` numbering, labels and revisions. Never invent missing facts. Record each mapping or exclusion against the original file and row or record ID in the private decision log.
3. Preview only `working/`. Choose a fresh report name for each run.

   ```powershell
   $report = "$staging\reports\preview-001.json"
   if (Test-Path -LiteralPath $report) { throw 'Choose a new preview number.' }
   python .\imports\validators\validate_import.py "$staging\working" `
     --mode private-review --reference-data .\data\approved --report $report | Out-Null
   if ($LASTEXITCODE -ne 0) { throw 'Preview failed. Review the private report or command error.' }
   $preview = Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
   if (!$preview.summary.inputRecords) { throw 'No candidate records found.' }
   $preview.summary
   ```

   The validator reads JSON and CSV recursively. Never pass the staging root. Repeat `--reference-data` for authorized private references if necessary. Reference records are not promotion candidates.
4. Reconcile input counts by type with the source inventory and mapping log. Investigate missing, extra or split records; the reported 174 is not a verified total. Review errors, unresolved references, duplicate candidates, classification labels and screening warnings. Keep reports private: they contain paths and record IDs.
5. Confirm `original/` is unchanged before any decision:

   ```powershell
   $recorded = Import-Csv -LiteralPath $manifest
   $current = Get-OriginalManifest
   if (Compare-Object $recorded $current -Property Path, SHA256 -CaseSensitive) {
     throw 'Original files changed. Stop and reconcile with the source archive.'
   }
   ```

6. Record findings in `decisions/`. Correct only working copies, then repeat steps 3-5. A changed candidate requires a new review.

## Import capabilities

| Capability | Status | Mechanism |
| --- | --- | --- |
| JSON and CSV imports | Available | `validate_import.py` with entity-prefixed files or envelopes |
| Schema validation | Available | Draft 2020-12 entity schemas |
| Stable identifier checks | Available | ID pattern, duplicate IDs across inputs and references, source-document IDs equal to `exactFilename` rejected |
| Relationship integrity | Available | Typed references resolved against inputs and `--reference-data` |
| Duplicate detection | Available for source documents | Matching hashes, matching filenames, or equal sizes with different binary hashes trigger review |
| Project-name crosswalk review | Proposed | Private crosswalk described below; no schema or validator support |
| Import preview reports | Available | `--report` into the private `reports/` folder |
| Explicit approval before promotion | Process defined | Promotion gate below |
| Preservation of original records | Process defined | Manifest checks; the validator never modifies inputs or overwrites them with reports |

## Project-name crosswalk

Historical records may use several names for one project, or the same name for different projects. Review each occurrence in its source context, not by name alone. Keep the crosswalk private in `crosswalk/`, outside `working/`. Proposed columns:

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

1. The preview has no errors, the original manifest matches, counts reconcile and all references resolve.
2. Reviewers have resolved duplicate candidates and confirmed any required project mappings with evidence. Hold pending, disputed or unmatched records.
3. Technical claims keep their evidence classifications. `CONFIRMED_FINDING` requires explicit technical approval, and historical findings never become field procedures automatically.
4. Command Center explicitly approves **manual promotion**. Log the decision, reviewer, date, record IDs, reviewed working-file hashes, report and destination in `decisions/`. Restricted records stay private; hold them until a private destination is approved. A successful preview does not authorize promotion.
5. Only synthetic, explicitly `PUBLIC` records may be proposed here. Each requires separate publication approval. Validate the proposed public set with `--mode public-export` using only public references. Require `publicExportEligible: true` and human release review **before** pushing to any public branch. Recheck the complete set in `data/approved/` and use a reviewed pull request. Never include restricted IDs, private reports or source files.

The test suite rejects files in `data/approved/` that are misplaced or ineligible for public export.

## Conflicts and corrections

Never overwrite approved evidence. When staged and approved records disagree, keep both observations and their sources. Flag whether the difference is a revision or a contradiction, and recommend verification. The validator reports an input record whose ID matches reference data as a duplicate stable ID. Updates to approved records therefore need a reviewed revision workflow.

## Known limitations

- The Phase 2A package has not been inspected. It may need mapping before it matches the schemas.
- Duplicate candidates stay flagged after a reviewed duplicate group exists.
- Sensitive-content screening is pattern-based and does not replace human review.
- The destination for approved restricted records has not been decided.
