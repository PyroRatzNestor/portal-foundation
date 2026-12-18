# Manual import workflow

## Supported inputs

- JSON: one record, an array of records, or a versioned `{ "formatVersion": "1.0", "entityType": "...", "records": [...] }` envelope.
- CSV: one entity type per file, using a template in `imports/templates/`. Arrays and objects are entered as JSON text in their CSV cell; booleans and numbers use JSON literals.
- Spreadsheet applications: open or save the CSV templates in Excel or similar software. This phase does not read `.xlsx` workbooks directly.
- Documents, images, and GIS information are represented by reviewed metadata and references only; this tool does not upload or inspect binary attachments or map data.

The input filename should start with the entity name when JSON does not declare `entityType`. For example, `project-import.json` uses the Project schema. Supported names include `source-document`, `technical-finding`, and `verification`. A stable ID may contain periods, but must not be a known document, spreadsheet, image, archive, or other file name (such as `manual.pdf`); store that value in `exactFilename`.

For extractions, preserve source wording that is not represented by normalized fields in `sourceConversationCountText` and `verificationStatusText`. A `CHAT-###` or `COW-###` ID that disagrees with a supplied collection or extraction number is flagged for review, not renumbered.

## Prepare and review

1. Copy the relevant template to a local working folder outside the public repository if its contents are customer-restricted. For historical archive packages, follow [the private staging workflow](historical-import.md).
2. Use stable IDs and fill only facts present in the sources. Leave unknown fields blank.
3. Check source URLs and file locations for private sharing tokens before preparing a public example. Never put passwords or access tokens into records.
4. Run the report-only validator:

   ```sh
   python -m pip install -r requirements.txt
   python imports/validators/validate_import.py imports
   ```

5. To resolve references against existing local records, include a reference directory:

   ```sh
   python imports/validators/validate_import.py /path/to/import-files \
     --reference-data /path/to/reference-records \
     --report /path/to/review-report.json
   ```

   Save reports outside input and reference directories. `--report` rejects an input or reference file, even through a link. A separate existing report is replaced.

6. Review all schema errors, missing references, missing-information notices, classification-label mismatches, duplicate candidates, and the `derivedNavigation` section. Derived inbound and one-way extraction links are navigation only; they do not alter source-recorded relationship direction. Correct records manually and rerun.
7. A person reviews and accepts the records separately. The command never writes accepted records or alters inputs. Do not commit customer material to this public repository.

The command reports each validation issue with its file, record, and field path. Non-PUBLIC records are flagged for secure handling; validation does not make them safe to commit.

## Private review and public export modes

| | `private-review` (default) | `public-export` |
| --- | --- | --- |
| Purpose | Examine restricted records locally | Check whether candidates may be proposed for public release |
| `INTERNAL`, `CUSTOMER_RESTRICTED`, or `CONFIDENTIAL` | Warning | Error |
| Missing `accessClassification` | Allowed; recommended-field warning for organizations only | Error |
| Missing or non-approved publication approval | Not checked | Error |
| Blocking sensitive-content finding | Warning (`blocksPublicExport: true`) | Error |
| Review-only sensitive-content finding | Warning | Warning |

```sh
python imports/validators/validate_import.py /path/to/public-candidates \
  --mode public-export \
  --report /path/to/public-review.json
```

`--public-export` is an alias for `--mode public-export`. Neither mode copies, publishes, moves, approves, or modifies records. `publicExportEligible` is true only in public-export mode when there are no errors, no unresolved duplicate candidates, and no blocking security findings. Every input record must be explicitly `PUBLIC` and carry explicit publication approval.

### Publication approval

Recognized approval fields are `publicationApproved: true`, `publicationApproval: true`, `publicationApprovalStatus: "APPROVED"`, or a `publicationApproval` object with `approved: true` and/or `status: "APPROVED"`. Every approval field that is present must be positive: missing, `false`, `null`, pending, rejected, lower-case, or conflicting values are rejected. In CSV, use a `publicationApprovalStatus` column set to `APPROVED`. CSV cells such as `true` stay text and are not treated as approval. These fields are external review metadata and are independent of `sourceInspectionStatus`, `contentInspected`, and `technicalApprovalStatus`. Source inspection or technical approval never counts as publication approval.

### Sensitive-content screening

The validator scans every string value, including nested objects and arrays, and checks field names. It reports findings in `securityFindings` and `issues` with the record ID, field path, category, severity, `blocksPublicExport`, and a recommended review action. Flagged values are withheld from reports, including schema-error messages.

Blocking categories:

- `PRIVATE_SHARING_LINK`: OneDrive, SharePoint, Google Drive, and Dropbox links.
- `PRIVATE_FILE_PATH`: user profiles, OneDrive sync folders, network shares, `file:` URIs, and other local drive paths.
- `CREDENTIAL`, `PRIVATE_KEY`, `CONNECTION_STRING`: common token formats, Bearer/Basic values, password, key, or token assignments, private key blocks, and connection strings with embedded credentials.
- `RESTRICTION_MARKER`: markers such as "confidential", "internal use only", "customer restricted", or "do not distribute".
- `GIS_COORDINATES`: precise coordinates with at least four decimal places, degree-minute-second coordinates, or coordinate-named fields.
- `FINANCIAL_DETAIL`: currency amounts together with quotation, pricing, cost, or margin terms, and price- or cost-named fields.
- `NETWORK_CONFIGURATION`: MAC addresses, IP addresses next to network terms, and network-named fields.

Ambiguous content is reported as a non-blocking warning for human review. Examples are "proprietary", a currency amount without pricing terms, a Windows system path such as `C:\ProgramData`, a bare IP address, or wording such as "the password is …".

### Limitations and human review

Screening is a conservative, pattern-based aid. It cannot identify every form of confidential information. It does not recognize customer names, personal contact details, free-form credentials without `:` or `=` (for example, "login admin / admin123"), IPv6 addresses, or sensitive content inside referenced binary documents. Reference-data files are used only to resolve IDs and are not screened as export candidates. `publicExportEligible` does not mean human security review has been completed: a person must still review and approve every public release. This repository does not provide production authentication, authorization, tenant isolation, or data-loss prevention.

### Handling rejected records

Keep rejected or restricted records in secure local storage outside this public repository. Do not commit, paste, or attach them to issues or pull requests. Remove or generalize the flagged content in the source record, or reclassify the record, then rerun the validator. If a flagged credential may be real, rotate or revoke it and check repository history before pushing. Reports withhold flagged values, but they still include file paths and record IDs, so share reports only with authorized reviewers.

## Duplicate review

The validator flags matching binary SHA-256 values as exact binary duplicate candidates, matching normalized-content hashes as same-content candidates (only when produced by the same documented normalization), and equal file sizes with different hashes for manual review. A repeated filename is only a clue, not proof. Equal file size alone never establishes a duplicate.

Use a duplicate-group record to retain member IDs, comparison evidence, important differences, recommended disposition, review state, and a controlling document only when confirmed. Never automatically delete, merge, or supersede documents, and do not assume the newest filename is authoritative.
