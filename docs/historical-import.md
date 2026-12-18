# Historical import and private staging

Phase 2 prepares historical archive records for review and promotion. No historical records have been imported or promoted. The Phase 2A private staging package is reported to contain 174 historical records with restricted project metadata. The original is stored in OneDrive. With Command Center authorization, it was reviewed in a private staging folder outside this repository, and its 24 extraction records were validated in a private pilot. None of its content is committed here.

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

Run these steps in a private Windows PowerShell session from the repository root, with the [Phase 1 prerequisites](../README.md#quick-start). For a rehearsal, use only synthetic files in a separate temporary staging folder. To continue earlier work, see [Resume an interrupted session](#resume-an-interrupted-session); never rerun step 2.

1. Start every session, including a resumed one, with this setup. It defines variables and functions only.

   ```powershell
   # Session setup: run at the start of every session, including a resumed one.
   $ErrorActionPreference = 'Stop'
   $staging = 'D:\Private\private-staging\batch-001'  # replace with your external folder
   $working = "$staging\working"  # the working set to preview; see step 7 for corrections
   $references = @()  # optional authorized reference folders outside $working, such as @("$staging\references")
   $original = (Resolve-Path -LiteralPath "$staging\original").Path
   $manifest = "$staging\manifests\original-sha256.csv"
   function Get-FileManifest([string]$Folder, [string]$Label = '', [string[]]$Extension = @()) {
     $root = (Resolve-Path -LiteralPath $Folder).Path
     foreach ($file in @(Get-ChildItem -LiteralPath $root -Recurse -File -Force | Sort-Object FullName)) {
       if ($Extension.Count -and $Extension -notcontains $file.Extension.ToLowerInvariant()) { continue }
       $path = $file.FullName.Substring($root.Length + 1)
       if ($Label) { $path = "$Label\$path" }
       [pscustomobject]@{ Path = $path; SHA256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash }
     }
   }
   function Get-OriginalManifest {
     $files = @(Get-FileManifest $original)
     if (!$files.Count) { throw 'No original files found.' }
     $files
   }
   function Assert-OriginalUnchanged {
     if (!(Test-Path -LiteralPath $manifest)) { throw 'No baseline manifest. See Recovery.' }
     $recorded = @(Import-Csv -LiteralPath $manifest)
     if (!$recorded.Count) { throw 'The baseline manifest is empty. See Recovery.' }
     if (Compare-Object $recorded @(Get-OriginalManifest) -Property Path, SHA256 -CaseSensitive) {
       throw 'Original files changed. Stop and reconcile with the source archive.'
     }
   }
   function Get-PreviewInputs {
     $inputs = @(Get-FileManifest $working (Split-Path -Leaf $working) '.json', '.csv')
     if (!$inputs.Count) { throw 'No JSON or CSV files found in the working folder.' }
     $inputs
     $number = 0
     foreach ($folder in @($references)) {
       $number++
       Get-FileManifest $folder "references\$number" '.json', '.csv'
     }
     foreach ($folder in 'schemas', 'src', 'imports\validators', 'data\approved') {
       Get-FileManifest $folder "repository\$folder" '.json', '.csv', '.py'
     }
   }
   function Get-NextReportPath([string]$Prefix) {
     $reports = "$staging\reports"
     New-Item -ItemType Directory -Force $reports | Out-Null
     $last = 0
     foreach ($file in @(Get-ChildItem -LiteralPath $reports -File -Force)) {
       if ($file.Name -match "^$([regex]::Escape($Prefix))-(\d+)\." -and [int]$Matches[1] -gt $last) {
         $last = [int]$Matches[1]
       }
     }
     '{0}\{1}-{2:000}.json' -f $reports, $Prefix, ($last + 1)
   }
   ```

2. In the first session only, record a manifest of `original/`. Stop on any read or hashing failure. Never regenerate the baseline to resolve a mismatch. The manifest is written under a temporary name and renamed when complete.

   ```powershell
   # Baseline: first session only.
   if (Test-Path -LiteralPath $manifest) { throw 'A baseline manifest already exists. Run the resume check instead.' }
   if (Test-Path -LiteralPath "$manifest.partial") { throw 'Baseline recording was interrupted. See Recovery.' }
   $baseline = @(Get-OriginalManifest | Sort-Object Path)
   New-Item -ItemType Directory -Force "$staging\manifests" | Out-Null
   $baseline | Export-Csv -LiteralPath "$manifest.partial" -NoClobber -NoTypeInformation -Encoding UTF8
   Move-Item -LiteralPath "$manifest.partial" -Destination $manifest
   ```

3. Prepare only JSON and CSV metadata in `$working`, never in `original/`. Use filenames such as `project-batch.json` or `extraction-batch.csv`, or a version 1 JSON envelope with `entityType`. Use the [CSV templates](../imports/templates/) and save JSON as UTF-8 **without** a byte-order mark (Windows PowerShell 5.1 `-Encoding UTF8` adds one). Preserve source IDs, separate `CHAT-` and `COW-` numbering, labels, link direction and revisions. Copy source wording that has no normalized equivalent into its [verbatim field](data-model.md#original-wording). Never invent missing facts. Record each mapping, recovered value or exclusion against the original file and row or record ID in the private decision log.
4. Preview `$working`. Each run takes the next free report number and first records the exact inputs it validates: working files, any reference folders in `$references`, and the repository's schemas, validator and approved data.

   ```powershell
   # Preview: writes preview-NNN.inputs.csv, then preview-NNN.json.
   $report = Get-NextReportPath 'preview'
   $inputManifest = $report -replace '\.json$', '.inputs.csv'
   $inputs = @(Get-PreviewInputs)
   $inputs | Export-Csv -LiteralPath $inputManifest -NoClobber -NoTypeInformation -Encoding UTF8
   $referenceArgs = @('--reference-data', '.\data\approved')
   foreach ($folder in @($references)) { $referenceArgs += '--reference-data', $folder }
   python .\imports\validators\validate_import.py $working `
     --mode private-review @referenceArgs --report $report | Out-Null
   if ($LASTEXITCODE -ne 0) { throw 'Preview failed. Review the private report or command error.' }
   if (Compare-Object $inputs @(Get-PreviewInputs) -Property Path, SHA256 -CaseSensitive) {
     throw 'Inputs changed during the preview. Keep both files and run a new preview.'
   }
   $preview = Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
   if (!$preview.summary.inputRecords) { throw 'No candidate records found.' }
   $preview.summary
   ```

   The validator reads JSON and CSV recursively. Never set `$working` to the staging root. To resolve authorized private reference records, list their folders in `$references` during setup; never add `--reference-data` by hand, or the input manifest and resume check cannot detect changes to them. Reference records are not promotion candidates. Every file under `$working` belongs to one preview, so equivalent JSON and CSV copies of the same records there report duplicate stable IDs. Compare representations in separate working sets, such as `working-003-json/` and `working-003-csv/`, and preview each on its own. The validator itself replaces an existing report file; the numbering above is what keeps earlier reports.
5. Reconcile input counts by type with the source inventory and mapping log. Investigate missing, extra or split records; the reported 174 is not a verified total. Review errors, unresolved references, duplicate candidates, classification labels, screening warnings and `derivedNavigation`. Keep reports and input manifests private: they contain paths and record IDs.
6. Confirm `original/` is unchanged before any decision:

   ```powershell
   Assert-OriginalUnchanged
   ```

7. Record findings in `decisions/`. Correct only working copies. Keep each reviewed working set: put corrections in a new sibling folder such as `working-002/`, set `$working` to it, then repeat steps 4-6. A changed candidate requires a new review.

## Resume an interrupted session

Run the session setup (step 1) with the same `$working` and `$references` as the earlier session, then this check. It writes nothing. It never recreates the baseline or reruns a preview.

```powershell
# Resume check: run after the session setup whenever you continue earlier work.
if (!(Test-Path -LiteralPath $manifest) -and (Test-Path -LiteralPath "$manifest.partial")) {
  throw 'Baseline recording was interrupted. See Recovery.'
}
Assert-OriginalUnchanged
$current = @(Get-PreviewInputs)
$latest = @(Get-ChildItem -LiteralPath "$staging\reports" -File -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -match '^preview-\d+\.inputs\.csv$' } |
  Sort-Object { [int]($_.Name -replace '^preview-(\d+)\..*$', '$1') }) | Select-Object -Last 1
if (!$latest) { 'Resume: no preview has recorded inputs yet. Continue with step 4.' }
else {
  $name = $latest.Name -replace '\.inputs\.csv$'
  $complete = $false
  try {
    $parsed = Get-Content -LiteralPath "$staging\reports\$name.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $complete = [bool]$parsed.summary
  } catch { }
  if (!$complete) { "Resume: $name is incomplete. Keep its files and run a new preview (step 4)." }
  elseif (Compare-Object @(Import-Csv -LiteralPath $latest.FullName) $current -Property Path, SHA256 -CaseSensitive) {
    "Resume: inputs, references, schemas or validator changed since $name. Run a new preview; changed records need a new review."
  }
  else { "Resume: inputs match $name. Reuse that report and continue with step 5." }
}
```

Previews made before this procedure have no input manifest. The check ignores them and asks for a new preview, which takes the next free number.

### Recovery

| Message | Meaning | Action |
| --- | --- | --- |
| `No baseline manifest` | First session, or the manifest is missing | With no earlier work, run step 2. Otherwise stop and locate the manifest; never regenerate it. |
| `Baseline recording was interrupted` | Step 2 stopped before the rename | Confirm `original/` against the source archive, delete only `original-sha256.csv.partial`, then run step 2. |
| `The baseline manifest is empty` | The manifest is damaged | Stop. Restore it from a backup or reconcile in `decisions/`; never regenerate it over existing work. |
| `Original files changed` | `original/` differs from its baseline | Stop. Restore the original from the source archive and record the discrepancy. |
| `No JSON or CSV files found` | `$working` is wrong or empty | Check `$working`. Recreate working copies only from `original/`, and record it. |
| `<name> is incomplete` | A preview stopped before its report was readable | Keep its files and run step 4; it uses the next number. |
| `Inputs changed during the preview` | Files changed while the validator ran | Keep both files, find the cause, then run step 4. |
| `inputs, references, schemas or validator changed` | Working files, reference folders or repository checks changed since the last preview | Run step 4. Changed records need a new review. |
| `inputs match` | Nothing changed since that preview | Reuse its report. |

Never delete, rename or edit an earlier report, input manifest or decision log to recover.

## Import capabilities

| Capability | Status | Mechanism |
| --- | --- | --- |
| JSON and CSV imports | Available | `validate_import.py` with entity-prefixed files or envelopes |
| Schema validation | Available | Draft 2020-12 entity schemas |
| Stable identifier checks | Available | ID pattern; duplicate IDs across inputs and references; IDs equal to `exactFilename` or ending in a file extension rejected; Chat/CoWork numbering conflicts warned |
| Relationship integrity | Available | Typed references resolved against inputs and `--reference-data`; derived inbound and one-way extraction links reported for navigation only |
| Duplicate detection | Available for source documents | Matching hashes, matching filenames, or equal sizes with different binary hashes trigger review |
| Project-name crosswalk review | Proposed | Private crosswalk described below; no schema or validator support |
| Import preview reports | Available | Numbered reports with input manifests in the private `reports/` folder |
| Resuming interrupted work | Process defined | Session setup and resume check above |
| Explicit approval before promotion | Process defined | Promotion gate below |
| Preservation of original records | Process defined | Manifest checks, separate working sets, verbatim wording fields; the validator never modifies inputs or overwrites them with reports |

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

- Only the 24 Phase 2A extraction records have been piloted. Other entity types in the package may need mapping changes.
- Only extractions have verbatim wording fields. Other entities can still lose qualifiers or additional labels during normalization; record them in the private decision log.
- Derived navigation covers extraction-to-extraction links only.
- Duplicate candidates stay flagged after a reviewed duplicate group exists.
- Sensitive-content screening is pattern-based and does not replace human review.
- The destination for approved restricted records has not been decided.
