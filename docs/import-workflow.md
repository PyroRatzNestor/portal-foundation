# Manual import workflow

## Supported inputs

- JSON: one record, an array of records, or a versioned `{ "formatVersion": "1.0", "entityType": "...", "records": [...] }` envelope.
- CSV: one entity type per file, using a template in `imports/templates/`. Arrays and objects are entered as JSON text in their CSV cell; booleans and numbers use JSON literals.
- Spreadsheet applications: open or save the CSV templates in Excel or similar software. This phase does not read `.xlsx` workbooks directly.
- Documents, images, and GIS information are represented by reviewed metadata and references only; this tool does not upload or inspect binary attachments or map data.

The input filename should start with the entity name when JSON does not declare `entityType`. For example, `project-import.json` uses the Project schema. Supported names include `source-document`, `technical-finding`, and `verification`.

## Prepare and review

1. Copy the relevant template to a local working folder outside the public repository if its contents are customer-restricted.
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

6. Review all schema errors, missing references, missing-information notices, classification-label mismatches, and duplicate candidates. Correct records manually and rerun.
7. A person reviews and accepts the records separately. The command never writes accepted records or alters inputs. Do not commit customer material to this public repository.

The command reports each validation issue with its file, record, and field path. Non-PUBLIC records are flagged for secure handling; validation does not make them safe to commit.

## Private review and public export modes

The default `private-review` mode allows restricted records for local examination. It reports their classification as a warning and never publishes or modifies data.

Use strict public-export eligibility separately:

```sh
python imports/validators/validate_import.py /path/to/public-candidates \
  --mode public-export \
  --report /path/to/public-review.json
```

`--public-export` is an alias for `--mode public-export`. Public-export mode does not copy or publish files; it only marks a report eligible when every input record is explicitly classified `PUBLIC` and carries explicit publication approval, no errors exist, and no unresolved duplicate candidates are reported.

The approval signal may be `publicationApproved: true`, `publicationApproval: true`, `publicationApprovalStatus: "APPROVED"`, or a publication approval object with `approved: true` or `status: "APPROVED"`. These fields are external review metadata and do not replace the entity schemas or imply technical approval. A record without both explicit classification and approval is rejected for public export. UI visibility, repository visibility, or a PUBLIC label on an organization does not make child records safe for publication.

## Duplicate review

The validator flags matching binary SHA-256 values as exact binary duplicate candidates, matching normalized-content hashes as same-content candidates (only when produced by the same documented normalization), and equal file sizes with different hashes for manual review. A repeated filename is only a clue, not proof. Equal file size alone never establishes a duplicate.

Use a duplicate-group record to retain member IDs, comparison evidence, important differences, recommended disposition, review state, and a controlling document only when confirmed. Never automatically delete, merge, or supersede documents, and do not assume the newest filename is authoritative.
