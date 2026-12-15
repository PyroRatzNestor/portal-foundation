import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from src.library.validator import (
    SCHEMA_FILES,
    SCHEMA_DIR,
    _load_csv,
    _validator_for,
    validate_paths,
)

ROOT = Path(__file__).resolve().parents[1]


class SchemaAndExampleTests(unittest.TestCase):
    def test_all_entity_schemas_are_valid_json_schema(self):
        common = json.loads((SCHEMA_DIR / "common.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(common)
        for schema_file in SCHEMA_FILES.values():
            with self.subTest(schema=schema_file):
                schema = json.loads((SCHEMA_DIR / schema_file).read_text(encoding="utf-8"))
                Draft202012Validator.check_schema(schema)
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_synthetic_examples_validate_and_references_resolve(self):
        files = sorted((ROOT / "data/examples").glob("*.json"))
        report = validate_paths(files)
        self.assertEqual(report["summary"]["errors"], 0, report["issues"])
        self.assertGreaterEqual(report["summary"]["warnings"], 1)
        self.assertFalse(report["accepted"])
        self.assertTrue(report["duplicateCandidates"])

    def test_static_examples_use_public_classification(self):
        for path in (ROOT / "data/examples").glob("*.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            records = payload if isinstance(payload, list) else [payload]
            for record in records:
                if "accessClassification" in record:
                    self.assertEqual(record["accessClassification"], "PUBLIC", path.name)

    def test_source_inspection_does_not_infer_technical_approval(self):
        record = {
            "id": "sample-finding",
            "verificationStatus": {
                "sourceClassification": "USER_REPORTED",
                "sourceClassificationLabel": "USER-REPORTED",
                "sourceInspectionStatus": "CONTENT_INSPECTED",
                "technicalApprovalStatus": "NOT_REVIEWED",
            },
        }
        self.assertEqual(list(_validator_for("technical-finding").iter_errors(record)), [])

    def test_confirmed_finding_requires_explicit_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "technical-finding.json"
            path.write_text(json.dumps({
                "id": "sample-finding",
                "findingType": "CONFIRMED_FINDING",
                "verificationStatus": {
                    "sourceClassification": "VERIFIED_SOURCE",
                    "sourceClassificationLabel": "VERIFIED SOURCE",
                    "sourceInspectionStatus": "CONTENT_INSPECTED",
                    "technicalApprovalStatus": "NOT_REVIEWED",
                },
            }), encoding="utf-8")

            report = validate_paths([path])
            self.assertTrue(any(
                "requires explicit technical approval" in item["message"]
                for item in report["issues"]
            ))

    def test_csv_templates_match_their_schema_properties(self):
        for entity_type, schema_filename in SCHEMA_FILES.items():
            with self.subTest(entity=entity_type):
                template = ROOT / "imports/templates" / f"{entity_type}.csv"
                if entity_type == "verification":
                    template = ROOT / "imports/templates/verification.csv"
                with template.open(newline="", encoding="utf-8") as file:
                    headers = next(csv.reader(file))
                schema = json.loads((SCHEMA_DIR / schema_filename).read_text(encoding="utf-8"))
                self.assertEqual(set(headers), set(schema["properties"]))


class ImportValidationTests(unittest.TestCase):
    def test_csv_referenced_object_matches_json_and_preserves_null_and_missing(self):
        status = {
            "sourceClassification": "USER_REPORTED",
            "sourceClassificationLabel": "USER-REPORTED",
            "sourceInspectionStatus": "CONTENT_INSPECTED",
            "technicalApprovalStatus": "NOT_REVIEWED",
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            csv_path = root / "source-document.csv"
            json_path = root / "source-document.json"
            expected = {"id": "sample-doc", "verificationStatus": status,
                        "contentInspected": False, "fileSizeBytes": None}
            with csv_path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=[
                    "id", "verificationStatus", "contentInspected", "fileSizeBytes", "revision"
                ])
                writer.writeheader()
                writer.writerow({"id": "sample-doc", "verificationStatus": json.dumps(status),
                                 "contentInspected": "false", "fileSizeBytes": "null", "revision": ""})
            json_path.write_text(json.dumps(expected), encoding="utf-8")
            self.assertEqual(_load_csv(csv_path, "source-document"), [expected])
            self.assertEqual(
                [issue["message"] for issue in validate_paths([csv_path])["issues"]],
                [issue["message"] for issue in validate_paths([json_path])["issues"]],
            )

    def test_malformed_referenced_csv_object_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source-document.csv"
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["id", "verificationStatus"])
                writer.writerow(["sample-document", "{bad json}"])
            report = validate_paths([path])
            self.assertTrue(any("expected JSON-encoded" in issue["message"]
                                for issue in report["issues"]))

    def test_csv_primitive_and_collection_types_are_decoded(self):
        from src.library.validator import _parse_csv_value

        cases = [
            ({"type": "integer"}, "42", 42),
            ({"type": "number"}, "4.25", 4.25),
            ({"type": "boolean"}, "false", False),
            ({"type": "array", "items": {"type": "string"}}, '["a","b"]', ["a", "b"]),
            ({"type": "object", "additionalProperties": True}, '{"key":"value"}', {"key": "value"}),
            ({"type": ["string", "null"]}, "null", None),
        ]
        for schema, value, expected in cases:
            with self.subTest(schema=schema):
                self.assertEqual(
                    _parse_csv_value(value, schema, "synthetic.csv$.field"),
                    expected,
                )

    def test_private_review_allows_restricted_records_but_public_export_rejects_them(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "organization.json"
            path.write_text(json.dumps({
                "id": "restricted-org",
                "name": "Private Organization",
                "accessClassification": "CUSTOMER_RESTRICTED",
            }), encoding="utf-8")

            private = validate_paths([path], validation_mode="private-review")
            public = validate_paths([path], validation_mode="public-export")
            self.assertFalse(private["summary"]["errors"])
            self.assertFalse(private["publicExportEligible"])
            self.assertTrue(public["summary"]["errors"])
            self.assertFalse(public["publicExportEligible"])
            self.assertTrue(any(
                "explicitly PUBLIC" in issue["message"]
                for issue in public["issues"]
            ))
            self.assertTrue(any(
                "explicit publication approval" in issue["message"]
                for issue in public["issues"]
            ))

    def test_public_export_accepts_explicit_public_data_and_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "organization.json"
            path.write_text(json.dumps({
                "id": "public-org",
                "name": "Public Organization",
                "accessClassification": "PUBLIC",
                "publicationApproved": True,
            }), encoding="utf-8")

            report = validate_paths([path], validation_mode="public-export")
            self.assertEqual(report["summary"]["errors"], 0)
            self.assertTrue(report["publicExportEligible"])

    def test_public_export_is_blocked_by_unresolved_duplicate_candidates(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "documents.json"
            documents = [
                {
                    "id": f"SRC-DUP-{n}",
                    "exactFilename": "same.pdf",
                    "accessClassification": "PUBLIC",
                    "publicationApproved": True,
                }
                for n in (1, 2)
            ]
            path.write_text(json.dumps({"formatVersion": "1.0", "entityType": "source-document", "records": documents}), encoding="utf-8")

            report = validate_paths([path], validation_mode="public-export")
            self.assertTrue(report["duplicateCandidates"])
            self.assertEqual(report["summary"]["errors"], 0, report["issues"])
            self.assertFalse(report["publicExportEligible"])

    def test_duplicate_ids_and_missing_references_are_errors(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            projects = root / "project.json"
            extractions = root / "extraction.json"
            projects.write_text(json.dumps([
                {"id": "same-project", "relatedExtractionIds": ["missing-chat"]},
                {"id": "same-project"},
            ]), encoding="utf-8")
            extractions.write_text(json.dumps({"id": "same-project"}), encoding="utf-8")

            report = validate_paths([projects, extractions])
            messages = [item["message"] for item in report["issues"] if item["severity"] == "error"]
            self.assertTrue(any("Duplicate stable ID" in message for message in messages))
            self.assertTrue(any("Missing extraction reference" in message for message in messages))

    def test_schema_errors_and_classification_label_mismatch_are_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "extraction.json"
            path.write_text(json.dumps({
                "id": "synthetic-chat",
                "collection": "OTHER",
                "extractionNumber": "1",
                "verificationStatus": {
                    "sourceClassification": "USER_REPORTED",
                    "sourceClassificationLabel": "HISTORICAL RECORD",
                    "sourceInspectionStatus": "CONTENT_INSPECTED",
                    "technicalApprovalStatus": "NOT_REVIEWED",
                },
            }), encoding="utf-8")

            report = validate_paths([path])
            messages = [item["message"] for item in report["issues"]]
            self.assertTrue(any("is not one of" in message for message in messages))
            self.assertTrue(any("Label does not match" in message for message in messages))
            self.assertTrue(any("Recommended information is missing" in item["message"] for item in report["issues"]))

    def test_versioned_json_envelope_and_reference_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            imports = root / "incoming.json"
            references = root / "references"
            references.mkdir()
            (references / "manufacturer.json").write_text(
                json.dumps({"id": "vendor-one", "name": "Synthetic Vendor"}),
                encoding="utf-8",
            )
            imports.write_text(json.dumps({
                "formatVersion": "1.0",
                "entityType": "equipment",
                "records": [{"id": "controller-one", "manufacturerId": "vendor-one"}],
            }), encoding="utf-8")

            report = validate_paths([imports], [references / "manufacturer.json"])
            self.assertEqual(report["summary"]["errors"], 0, report["issues"])
            self.assertEqual(report["summary"]["recordsByType"], {"equipment": 1})

    def test_invalid_csv_json_cell_is_reported_without_mutating_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "project.csv"
            original = "id,relatedExtractionIds\nsample-project,not-json\n"
            path.write_text(original, encoding="utf-8")

            report = validate_paths([path])
            self.assertEqual(report["summary"]["errors"], 1)
            self.assertIn("expected JSON-encoded", report["issues"][0]["message"])
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_csv_rows_with_extra_columns_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "project.csv"
            path.write_text("id,name\nsample-project,Example,unexpected\n", encoding="utf-8")

            report = validate_paths([path])
            self.assertEqual(report["summary"]["errors"], 1)
            self.assertIn("more values than header columns", report["issues"][0]["message"])

    def test_duplicate_group_controlling_document_must_be_confirmed_member(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            docs = root / "source-document.json"
            group = root / "duplicate-group.json"
            docs.write_text(json.dumps([{"id": "doc-a"}, {"id": "doc-b"}]), encoding="utf-8")
            group.write_text(json.dumps({
                "id": "group-a",
                "memberDocumentIds": ["doc-a", "doc-b"],
                "comparisonEvidence": ["synthetic evidence"],
                "importantDifferences": [],
                "recommendedDisposition": "Review manually",
                "reviewStatus": "PENDING_REVIEW",
                "controllingDocumentId": "doc-a",
            }), encoding="utf-8")

            report = validate_paths([docs, group])
            messages = [item["message"] for item in report["issues"] if item["severity"] == "error"]
            self.assertTrue(any("only after duplicate review is confirmed" in message for message in messages))

    def test_filename_cannot_be_used_as_source_document_id(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source-document.json"
            path.write_text(json.dumps({
                "id": "manual.pdf",
                "exactFilename": "manual.pdf",
            }), encoding="utf-8")

            report = validate_paths([path])
            self.assertTrue(any(
                "filename must not be used" in item["message"]
                for item in report["issues"]
            ))

    def test_cli_returns_nonzero_and_useful_report_for_invalid_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "project.json"
            path.write_text(json.dumps({"id": "bad id"}), encoding="utf-8")
            cli = ROOT / "imports/validators/validate_import.py"

            result = subprocess.run(
                [sys.executable, str(cli), str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("does not match", result.stdout)
            self.assertIn('"accepted": false', result.stdout)


if __name__ == "__main__":
    unittest.main()
