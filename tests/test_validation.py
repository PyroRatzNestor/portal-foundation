import base64
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from src.library.validator import (
    SCHEMA_FILES,
    SCHEMA_DIR,
    _entity_from_file,
    _load_csv,
    _load_json,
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
                with self.subTest(file=path.name, record=record.get("id")):
                    self.assertEqual(record.get("accessClassification"), "PUBLIC")

    def test_all_entity_schemas_allow_legacy_and_restricted_records(self):
        for entity_type in SCHEMA_FILES:
            with self.subTest(entity=entity_type):
                path = ROOT / "data/examples" / f"{entity_type}.json"
                payload = json.loads(path.read_text(encoding="utf-8"))
                record = payload[0] if isinstance(payload, list) else payload
                validator = _validator_for(entity_type)
                record.pop("accessClassification", None)
                self.assertTrue(validator.is_valid(record))
                record["accessClassification"] = "CUSTOMER_RESTRICTED"
                self.assertTrue(validator.is_valid(record))
                record["accessClassification"] = "INVALID"
                self.assertFalse(validator.is_valid(record))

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

    def test_extraction_verbatim_fields_match_between_csv_and_json(self):
        record = {
            "id": "CHAT-001",
            "sourceConversationCount": None,
            "sourceConversationCountText": "Notebook (multiple chats)",
            "verificationStatus": {
                "sourceClassification": "VERIFIED_SOURCE",
                "sourceClassificationLabel": "VERIFIED SOURCE",
                "sourceInspectionStatus": "CONTENT_INSPECTED",
                "technicalApprovalStatus": "NOT_REVIEWED",
            },
            "verificationStatusText": "VERIFIED SOURCE (located and text inspected)",
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            csv_path = root / "extraction.csv"
            json_path = root / "extraction.json"
            with csv_path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=list(record))
                writer.writeheader()
                writer.writerow({
                    **record,
                    "sourceConversationCount": "null",
                    "verificationStatus": json.dumps(record["verificationStatus"]),
                })
            json_path.write_text(json.dumps(record), encoding="utf-8")

            self.assertEqual(_load_csv(csv_path, "extraction"), [record])
            self.assertEqual(_load_json(json_path, "extraction")[1], [record])
            self.assertEqual(
                validate_paths([csv_path])["summary"]["errors"],
                validate_paths([json_path])["summary"]["errors"],
            )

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

    def test_filename_shaped_ids_are_rejected_without_rejecting_dotted_stable_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "extraction.json"
            records = [
                {"id": "Extraction_001_GT.docx", "exactFilename": "different.docx"},
                {"id": "sample-record.v1"},
                {"id": "sample-record.2026"},
            ]
            path.write_text(json.dumps(records), encoding="utf-8")

            report = validate_paths([path])
            filename_errors = [
                issue for issue in report["issues"]
                if "filename must not be used" in issue["message"]
            ]
            self.assertEqual(len(filename_errors), 1)
            self.assertEqual(filename_errors[0]["recordId"], "Extraction_001_GT.docx")

    def test_extraction_numbering_conflicts_warn_without_renumbering_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "extraction.json"
            records = [
                {"id": "CHAT-059", "collection": "CHAT", "extractionNumber": "059"},
                {"id": "COW-005", "collection": "COWORK", "extractionNumber": "005"},
                {"id": "CHAT-077", "collection": "COWORK", "extractionNumber": "001"},
            ]
            original = json.dumps(records)
            path.write_text(original, encoding="utf-8")

            report = validate_paths([path])
            self.assertEqual(report["summary"]["errors"], 0, report["issues"])
            warnings = [
                issue for issue in report["issues"]
                if "Chat/CoWork numbering disagrees" in issue["message"]
            ]
            self.assertEqual([issue["recordId"] for issue in warnings], ["CHAT-077"])
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_derived_extraction_navigation_does_not_rewrite_source_relationships(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "extraction.json"
            records = [
                {"id": "sample-chat-001", "relatedExtractionIds": ["sample-cow-001", "sample-cow-002"]},
                {"id": "sample-cow-001", "relatedExtractionIds": []},
                {"id": "sample-cow-002", "relatedExtractionIds": ["sample-chat-001"]},
            ]
            original = json.dumps(records)
            path.write_text(original, encoding="utf-8")

            report = validate_paths([path])
            navigation = report["derivedNavigation"]
            self.assertEqual(navigation["basis"], "DERIVED_NAVIGATION")
            self.assertEqual(navigation["relatedExtractionIds"]["sourceRecordedLinks"], 3)
            self.assertEqual(
                navigation["relatedExtractionIds"]["oneWayLinks"],
                [{"sourceExtractionId": "sample-chat-001", "targetExtractionId": "sample-cow-001"}],
            )
            self.assertEqual(
                navigation["relatedExtractionIds"]["inbound"],
                [
                    {"extractionId": "sample-chat-001", "inboundFromIds": ["sample-cow-002"]},
                    {"extractionId": "sample-cow-001", "inboundFromIds": ["sample-chat-001"]},
                    {"extractionId": "sample-cow-002", "inboundFromIds": ["sample-chat-001"]},
                ],
            )
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), records)
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_extraction_verbatim_fields_preserve_labels_without_approving(self):
        status = {
            "sourceClassification": "VERIFIED_SOURCE",
            "sourceClassificationLabel": "VERIFIED SOURCE",
            "sourceInspectionStatus": "CONTENT_INSPECTED",
            "technicalApprovalStatus": "NOT_REVIEWED",
        }
        record = {
            "id": "CHAT-001",
            "collection": "CHAT",
            "extractionNumber": "001",
            "sourceConversationCount": None,
            "sourceConversationCountText": "Notebook #1 (multiple chats)",
            "verificationStatus": status,
            "verificationStatusText": "VERIFIED SOURCE (located and text inspected); DUPLICATE REVIEW",
            "accessClassification": "PUBLIC",
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "extraction.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            report = validate_paths([path], validation_mode="public-export")

        self.assertEqual(report["summary"]["errors"], 1)
        self.assertFalse(report["publicExportEligible"])
        self.assertTrue(any("publication approval is required" in issue["message"] for issue in report["issues"]))
        self.assertIsNone(record["sourceConversationCount"])
        self.assertEqual(record["sourceConversationCountText"], "Notebook #1 (multiple chats)")
        self.assertEqual(record["verificationStatus"]["technicalApprovalStatus"], "NOT_REVIEWED")
        self.assertEqual(
            record["verificationStatusText"],
            "VERIFIED SOURCE (located and text inspected); DUPLICATE REVIEW",
        )

    def test_cli_rejects_reports_over_inputs_references_and_file_aliases(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "equipment.json"
            reference = root / "references" / "manufacturer.csv"
            reference.parent.mkdir()
            originals = {
                source: b'{"id":"sample-equipment","manufacturerId":"sample-maker"}',
                reference: b"id,name\nsample-maker,Synthetic Manufacturer\n",
            }
            alias = root / "report.json"

            for destination in (source, reference, alias):
                with self.subTest(destination=destination.name):
                    for path, content in originals.items():
                        path.write_bytes(content)
                    if destination == alias:
                        os.link(source, alias)
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "imports/validators/validate_import.py"),
                         str(source), "--reference-data", str(reference.parent), "--report", str(destination)],
                        capture_output=True, text=True, check=False,
                    )
                    for path, content in originals.items():
                        self.assertEqual(path.read_bytes(), content)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("--report must", result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_cli_replaces_a_separate_report_without_appending(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "manufacturer.json"
            source.write_text('{"id":"sample-maker","name":"Synthetic Manufacturer"}', encoding="utf-8")
            report = root / "report.json"
            report.write_text("previous report" * 200, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "imports/validators/validate_import.py"),
                 str(source), "--report", str(report)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(report.read_text(encoding="utf-8"), result.stdout)
            self.assertEqual(json.loads(result.stdout)["summary"]["inputRecords"], 1)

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


def _fictional(*parts: str) -> str:
    """Assemble fictional secret-shaped values at runtime so no literal token is committed."""
    return "".join(parts)


def _public(record: dict) -> dict:
    return {**record, "accessClassification": "PUBLIC", "publicationApproved": True}


class PublicExportSecurityTests(unittest.TestCase):
    def _validate(self, filename, records, mode="public-export"):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / filename
            path.write_text(json.dumps(records), encoding="utf-8")
            return validate_paths([path], validation_mode=mode)

    def _assert_not_exposed(self, report, *values):
        rendered = json.dumps(report, ensure_ascii=False)
        for value in values:
            self.assertNotIn(value, rendered)
            self.assertNotIn(json.dumps(value, ensure_ascii=False)[1:-1], rendered)

    def _assert_blocked(self, report, field_path, category, *sensitive_values):
        matches = [
            finding for finding in report["securityFindings"]
            if finding["fieldPath"] == field_path and finding["category"] == category
        ]
        self.assertTrue(matches, report["securityFindings"])
        self.assertTrue(all(item["blocksPublicExport"] for item in matches))
        self.assertTrue(all(item["severity"] == "error" for item in matches))
        self.assertFalse(report["publicExportEligible"])
        self._assert_not_exposed(report, *sensitive_values)

    def test_derived_navigation_withholds_sensitive_extraction_ids(self):
        secret_id = _fictional("sk_", "live_", "synthetic0001")
        report = self._validate("extraction.json", [
            {"id": secret_id, "relatedExtractionIds": ["sample-cow-001"]},
            {"id": "sample-cow-001", "relatedExtractionIds": []},
        ])

        navigation = report["derivedNavigation"]["relatedExtractionIds"]
        self.assertEqual(
            navigation["oneWayLinks"],
            [{"sourceExtractionId": "[WITHHELD]", "targetExtractionId": "sample-cow-001"}],
        )
        self.assertEqual(
            navigation["inbound"],
            [{"extractionId": "sample-cow-001", "inboundFromIds": ["[WITHHELD]"]}],
        )
        self._assert_not_exposed(report, secret_id)

    def test_public_export_blocks_private_onedrive_references_in_every_field_shape(self):
        share = "https://1drv.ms/f/s!FictionalShareId000"
        business = "https://fictional-my.sharepoint.com/personal/fictional_user/Documents/archive"
        live = "https://onedrive.live.com/?cid=FICTIONAL0000&id=FICTIONAL0000%21101"
        windows_path = "C:\\Users\\fictional.user\\OneDrive - Fictional Org\\Archive\\guide.pdf"
        mac_path = "/Users/fictional/Library/CloudStorage/OneDrive-Personal/archive/plan.pdf"
        cases = [
            ("source-document.json", {"id": "doc-ref", "sourceReference": share},
             "$.sourceReference", "PRIVATE_SHARING_LINK", share),
            ("source-document.json", {"id": "doc-loc", "sourceLocation": windows_path},
             "$.sourceLocation", "PRIVATE_FILE_PATH", windows_path),
            ("organization.json", {"id": "org-desc", "name": "Fictional", "description": f"Copy: {business}"},
             "$.description", "PRIVATE_SHARING_LINK", business),
            ("organization.json", {"id": "org-notes", "name": "Fictional", "notes": f"Synced from {mac_path}"},
             "$.notes", "PRIVATE_FILE_PATH", mac_path),
            ("property.json", {"id": "prop-map", "name": "Fictional", "mapReferences": [{"label": "Map", "url": live}]},
             "$.mapReferences[0].url", "PRIVATE_SHARING_LINK", live),
            ("asset.json", {"id": "asset-nested", "installationInformation": {"archive": {"folder": windows_path}}},
             "$.installationInformation.archive.folder", "PRIVATE_FILE_PATH", windows_path),
            ("manufacturer.json", {"id": "mfr-array", "name": "Fictional", "documentationReferences": ["synthetic:a", share]},
             "$.documentationReferences[1]", "PRIVATE_SHARING_LINK", share),
        ]
        for filename, record, field_path, category, value in cases:
            with self.subTest(field=field_path):
                report = self._validate(filename, [_public(record)])
                self._assert_blocked(report, field_path, category, value)

    def test_private_review_keeps_onedrive_records_available_as_warnings(self):
        share = "https://1drv.ms/f/s!FictionalShareId000"
        report = self._validate("source-document.json", [{
            "id": "restricted-doc",
            "sourceReference": share,
            "accessClassification": "CUSTOMER_RESTRICTED",
        }], mode="private-review")
        self.assertEqual(report["summary"]["errors"], 0, report["issues"])
        finding = report["securityFindings"][0]
        self.assertEqual(finding["category"], "PRIVATE_SHARING_LINK")
        self.assertEqual(finding["severity"], "warning")
        self.assertTrue(finding["blocksPublicExport"])
        self._assert_not_exposed(report, share)

    def test_public_export_blocks_recognized_credentials_without_exposing_them(self):
        api_key = _fictional("sk_", "live_", "FICTIONAL0000000000000000")
        aws_key = _fictional("AKIA", "FICTIONAL0000000")
        jwt = _fictional("eyJmaWN0aW9uYWwi", "OiJ0b2tlbiJ9.", "eyJzdWIiOiJmaWN0aW9uYWwifQ.", "RklDVElPTkFMMDAw")
        password = "Fict1onal-Only!"
        key_body = "RklDVElPTkFMIEtFWSBNQVRFUklBTA=="
        private_key = "\n".join([
            _fictional("-----BEGIN ", "RSA PRIVATE KEY-----"),
            key_body,
            _fictional("-----END ", "RSA PRIVATE KEY-----"),
        ])
        auth_token = "fictional-auth-token-0000-1111"
        db_password = "Fict1onalDbPass"
        cases = [
            ("api key", f"Integration api_key={api_key}", "CREDENTIAL", api_key),
            ("access key id", f"Archive sync key {aws_key}", "CREDENTIAL", aws_key),
            ("bearer token", f"Authorization: Bearer {jwt}", "CREDENTIAL", jwt),
            ("password assignment", f"admin password: {password}", "CREDENTIAL", password),
            ("private key", private_key, "PRIVATE_KEY", key_body),
            ("auth token", f"auth_token={auth_token}", "CREDENTIAL", auth_token),
            ("url connection string",
             f"postgresql://fictional_user:{db_password}@db.example.invalid:5432/archive",
             "CONNECTION_STRING", db_password),
            ("key-value connection string",
             f"Server=db.example.invalid;Database=archive;User Id=svc;Password={db_password};",
             "CONNECTION_STRING", db_password),
        ]
        for name, text, category, secret in cases:
            with self.subTest(case=name):
                report = self._validate("organization.json", [_public({
                    "id": "org-secret", "name": "Fictional", "description": text,
                })])
                self._assert_blocked(report, "$.description", category, text, secret)

    def test_nested_credentials_are_blocked_and_schema_errors_do_not_echo_them(self):
        secret = "Fict1onal-Nested-Secret"
        token = _fictional("ghp_", "FICTIONAL" * 4)
        cases = [
            ("technical-finding.json",
             {"id": "finding-nested", "observedValues": {"integration": {"apiKey": secret}}},
             "$.observedValues.integration.apiKey", secret),
            ("asset.json",
             {"id": "asset-nested", "installationInformation": {"access": {"notes": [f"token: {token}"]}}},
             "$.installationInformation.access.notes[0]", token),
            ("project.json",
             {"id": "project-array", "outstandingQuestions": [f"Is password={secret} still valid?"]},
             "$.outstandingQuestions[0]", secret),
            ("organization.json",
             {"id": "org-schema", "name": "Fictional", "description": {"password": secret}},
             "$.description.password", secret),
        ]
        for filename, record, field_path, value in cases:
            with self.subTest(field=field_path):
                report = self._validate(filename, [_public(record)])
                self._assert_blocked(report, field_path, "CREDENTIAL", value)
        schema_errors = [
            issue for issue in report["issues"]
            if issue["path"].endswith("$.description") and "category" not in issue
        ]
        self.assertTrue(schema_errors, report["issues"])
        self.assertTrue(all("withheld" in issue["message"] for issue in schema_errors))

    def test_public_export_rejects_every_non_public_classification(self):
        missing = object()
        for classification in ("INTERNAL", "CUSTOMER_RESTRICTED", "CONFIDENTIAL", missing, None, "SECRET", "public", ""):
            with self.subTest(classification=classification if classification is not missing else "missing"):
                record = {"id": "org-class", "name": "Fictional", "publicationApproved": True}
                if classification is not missing:
                    record["accessClassification"] = classification
                report = self._validate("organization.json", [record])
                self.assertFalse(report["publicExportEligible"])
                self.assertTrue(any(
                    issue["path"].endswith("$.accessClassification") and "explicitly PUBLIC" in issue["message"]
                    for issue in report["issues"]
                ), report["issues"])
        for classification in ("INTERNAL", "CUSTOMER_RESTRICTED", "CONFIDENTIAL"):
            with self.subTest(private_review=classification):
                report = self._validate("organization.json", [{
                    "id": "org-class", "name": "Fictional", "accessClassification": classification,
                }], mode="private-review")
                self.assertEqual(report["summary"]["errors"], 0, report["issues"])
                self.assertFalse(report["publicExportEligible"])

    def test_public_export_rejects_missing_false_null_pending_rejected_or_conflicting_approval(self):
        cases = {
            "missing": {},
            "false": {"publicationApproved": False},
            "null": {"publicationApproved": None},
            "string true": {"publicationApproved": "true"},
            "null approval": {"publicationApproval": None},
            "pending status": {"publicationApprovalStatus": "PENDING"},
            "rejected status": {"publicationApprovalStatus": "REJECTED"},
            "lowercase status": {"publicationApprovalStatus": "approved"},
            "pending object": {"publicationApproval": {"status": "PENDING"}},
            "rejected object": {"publicationApproval": {"approved": False, "status": "REJECTED"}},
            "approved but rejected status": {"publicationApproved": True, "publicationApprovalStatus": "REJECTED"},
            "approved object but pending": {"publicationApproval": {"approved": True, "status": "PENDING"}},
        }
        for name, approval in cases.items():
            with self.subTest(approval=name):
                report = self._validate("organization.json", [{
                    "id": "org-approval", "name": "Fictional", "accessClassification": "PUBLIC", **approval,
                }])
                self.assertFalse(report["publicExportEligible"])
                self.assertTrue(any(
                    "explicit publication approval" in issue["message"] for issue in report["issues"]
                ), report["issues"])

    def test_public_export_accepts_only_recognized_explicit_approval_forms(self):
        for approval in (
            {"publicationApproved": True},
            {"publicationApproval": True},
            {"publicationApprovalStatus": "APPROVED"},
            {"publicationApproval": {"approved": True}},
            {"publicationApproval": {"status": "APPROVED"}},
            {"publicationApproval": {"approved": True, "status": "APPROVED", "approvedBy": "fictional-reviewer"}},
        ):
            with self.subTest(approval=approval):
                report = self._validate("organization.json", [{
                    "id": "org-approved", "name": "Fictional", "accessClassification": "PUBLIC", **approval,
                }])
                self.assertEqual(report["summary"]["errors"], 0, report["issues"])
                self.assertTrue(report["publicExportEligible"])
                self.assertTrue(report["humanReviewRequired"])

    def test_source_inspection_and_technical_approval_are_not_publication_approval(self):
        report = self._validate("source-document.json", [{
            "id": "doc-technical",
            "accessClassification": "PUBLIC",
            "contentInspected": True,
            "verificationStatus": {
                "sourceClassification": "VERIFIED_SOURCE",
                "sourceClassificationLabel": "VERIFIED SOURCE",
                "sourceInspectionStatus": "CONTENT_INSPECTED",
                "technicalApprovalStatus": "APPROVED",
            },
        }])
        self.assertFalse(report["publicExportEligible"])
        self.assertTrue(any(
            issue["path"].endswith("$.publicationApproved") and "explicit publication approval" in issue["message"]
            for issue in report["issues"]
        ))

    def test_public_records_with_sensitive_content_are_blocked(self):
        cases = [
            ("customer network share", "organization.json",
             {"name": "Fictional", "description": "Drawings: \\\\fictional-fs01\\customers\\fictional-co\\plan.dwg"},
             "$.description", "PRIVATE_FILE_PATH"),
            ("customer drive path", "source-document.json",
             {"sourceLocation": "D:\\Customers\\Fictional Co\\Quotes\\rooftop.xlsx"},
             "$.sourceLocation", "PRIVATE_FILE_PATH"),
            ("restricted document reference", "source-document.json",
             {"sourceReference": "CUSTOMER RESTRICTED drawing set FICT-001; do not distribute"},
             "$.sourceReference", "RESTRICTION_MARKER"),
            ("coordinates in text", "property.json",
             {"name": "Fictional", "description": "Rooftop unit at 12.345678, -45.678901"},
             "$.description", "GIS_COORDINATES"),
            ("coordinates in nested map label", "property.json",
             {"name": "Fictional", "mapReferences": [{"label": "Pin 12.3456,-45.6789", "url": "https://example.invalid/map"}]},
             "$.mapReferences[0].label", "GIS_COORDINATES"),
            ("financial quotation", "organization.json",
             {"name": "Fictional", "description": "Quoted $12,500.00 for controller replacement at 18% margin."},
             "$.description", "FINANCIAL_DETAIL"),
            ("equipment configuration", "organization.json",
             {"name": "Fictional", "description": "Controller IP 10.20.30.40, MAC 00:1A:2B:3C:4D:5E"},
             "$.description", "NETWORK_CONFIGURATION"),
            ("confidential business notes", "organization.json",
             {"name": "Fictional", "description": "Confidential: fictional contract renewal negotiation notes."},
             "$.description", "RESTRICTION_MARKER"),
        ]
        for name, filename, record, field_path, category in cases:
            with self.subTest(case=name):
                report = self._validate(filename, [_public({"id": "public-sensitive", **record})])
                value = record[field_path.split(".")[1].split("[")[0]]
                values = [value] if isinstance(value, str) else []
                self._assert_blocked(report, field_path, category, *values)

    def test_nested_sensitive_field_names_are_blocked(self):
        report = self._validate("technical-finding.json", [_public({
            "id": "finding-config",
            "observedValues": {
                "site": {"latitude": 12.3456, "longitude": -45.6789},
                "network": {"ipAddress": "10.20.30.40"},
                "commercial": {"unitPrice": 1234.5},
            },
        })])
        self._assert_blocked(report, "$.observedValues.site.latitude", "GIS_COORDINATES", "12.3456")
        self._assert_blocked(report, "$.observedValues.network.ipAddress", "NETWORK_CONFIGURATION", "10.20.30.40")
        self._assert_blocked(report, "$.observedValues.commercial.unitPrice", "FINANCIAL_DETAIL", "1234.5")

    def test_sensitive_field_names_are_withheld_from_paths_and_messages(self):
        report = self._validate("technical-finding.json", [_public({
            "id": "finding-keyed",
            "unexpectedField": "synthetic",
            "observedValues": {"10.20.30.40 gateway": {"status": "online"}},
        })])
        self._assert_blocked(report, "$.observedValues.[WITHHELD]", "NETWORK_CONFIGURATION", "10.20.30.40")
        self.assertTrue(any(
            "'unexpectedField'" in issue["message"] for issue in report["issues"]
        ), report["issues"])

    def test_ambiguous_content_is_flagged_for_review_without_claiming_clearance(self):
        text = (
            "Uses a proprietary fictional bus protocol; replacement module about $40. "
            "Logs are written under C:\\ProgramData\\FictionalVendor\\logs."
        )
        report = self._validate("organization.json", [_public({
            "id": "org-ambiguous", "name": "Fictional", "description": text,
        })])
        categories = {finding["category"] for finding in report["securityFindings"]}
        self.assertEqual(categories, {"RESTRICTION_MARKER", "FINANCIAL_DETAIL", "PRIVATE_FILE_PATH"})
        for finding in report["securityFindings"]:
            self.assertEqual(finding["severity"], "warning")
            self.assertFalse(finding["blocksPublicExport"])
            self.assertIn("human review", finding["recommendedAction"].lower())
        self.assertEqual(report["summary"]["errors"], 0, report["issues"])
        self.assertTrue(report["publicExportEligible"])
        self.assertTrue(report["humanReviewRequired"])
        self.assertTrue(any("not mean human security review" in note for note in report["notes"]))
        self._assert_not_exposed(report, text)

    def test_synthetic_examples_and_benign_public_text_have_no_security_findings(self):
        examples = validate_paths(sorted((ROOT / "data/examples").glob("*.json")))
        self.assertEqual(examples["securityFindings"], [])
        report = self._validate("organization.json", [_public({
            "id": "org-benign",
            "name": "Example Controls Ltd.",
            "description": (
                "Firmware 10.2.0.1 notes are at https://example.invalid/docs. Records were listed in the "
                "OneDrive archive inventory. The password reset procedure is in section 4."
            ),
        })])
        self.assertEqual(report["securityFindings"], [])
        self.assertTrue(report["publicExportEligible"])

    def test_security_findings_include_review_fields_and_input_is_not_modified(self):
        secret = "Fict1onal-Structure-Secret"
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "organization.json"
            path.write_text(json.dumps(_public({
                "id": "org-structure", "name": "Fictional", "description": f"password={secret}",
            })), encoding="utf-8")
            original = path.read_bytes()
            report = validate_paths([path], validation_mode="public-export")
            self.assertEqual(path.read_bytes(), original)
        self.assertFalse(report["accepted"])
        finding = report["securityFindings"][0]
        self.assertEqual(finding["recordId"], "org-structure")
        self.assertEqual(finding["fieldPath"], "$.description")
        self.assertEqual(finding["category"], "CREDENTIAL")
        self.assertEqual(finding["severity"], "error")
        self.assertTrue(finding["recommendedAction"])
        self.assertTrue(finding["path"].endswith("organization.json#1$.description"))
        self.assertIn(finding, report["issues"])
        self.assertEqual(report["summary"]["blockingSecurityFindings"], 1)
        self._assert_not_exposed(report, secret)

    def test_csv_public_export_is_screened(self):
        share = "https://1drv.ms/x/s!FictionalCsvShare00"
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "organization.csv"
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["id", "name", "description", "accessClassification", "publicationApprovalStatus"])
                writer.writerow(["org-csv", "Fictional", f"Archive: {share}", "PUBLIC", "APPROVED"])
                writer.writerow(["org-csv-clean", "Fictional Clean", "Public summary.", "PUBLIC", "APPROVED"])
            report = validate_paths([path], validation_mode="public-export")
        self._assert_blocked(report, "$.description", "PRIVATE_SHARING_LINK", share)
        self.assertEqual({finding["recordId"] for finding in report["securityFindings"]}, {"org-csv"})

    def test_cli_public_export_blocks_secret_without_printing_it(self):
        secret = _fictional("sk_", "test_", "FICTIONALCLI00000000")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "organization.json"
            path.write_text(json.dumps(_public({
                "id": "org-cli", "name": "Fictional", "description": f"api_key={secret}",
            })), encoding="utf-8")
            report_path = Path(temporary) / "report.json"
            result = subprocess.run(
                [sys.executable, str(ROOT / "imports/validators/validate_import.py"), str(path),
                 "--public-export", "--report", str(report_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            saved = report_path.read_text(encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        self.assertIn('"CREDENTIAL"', result.stdout)
        self.assertIn('"publicExportEligible": false', result.stdout)
        for output in (result.stdout, result.stderr, saved):
            self.assertNotIn(secret, output)


def _approved_data_problems(root: Path) -> list[str]:
    """List approved-data files that are misplaced or ineligible for public export."""
    problems: list[str] = []
    data_files: list[Path] = []
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        relative = path.relative_to(root).as_posix()
        if relative in {".gitkeep", "README.md"}:
            continue
        folder = path.parent.name if path.parent.parent == root else None
        if path.suffix.lower() not in {".json", ".csv"} or folder not in SCHEMA_FILES:
            problems.append(f"{relative}: use JSON or CSV in data/approved/<entity-type>/")
            continue
        entity_type = _entity_from_file(path)
        if path.suffix.lower() == ".json":
            entity_type = _load_json(path, entity_type)[0]
        if entity_type != folder:
            problems.append(f"{relative}: entity type does not match folder {folder!r}")
        data_files.append(path)
    report = validate_paths(data_files, validation_mode="public-export")
    if not report["publicExportEligible"]:
        problems.extend(f"{issue['path']}: {issue['message']}" for issue in report["issues"])
    return problems


class ApprovedDataAndStagingTests(unittest.TestCase):
    def test_committed_approved_data_is_placed_and_eligible_for_public_export(self):
        self.assertEqual(_approved_data_problems(ROOT / "data/approved"), [])

    def test_approved_data_check_rejects_misplaced_restricted_or_unapproved_records(self):
        approved = {
            "id": "approved-maker",
            "name": "Fictional Maker",
            "accessClassification": "PUBLIC",
            "publicationApprovalStatus": "APPROVED",
        }
        unapproved = {key: value for key, value in approved.items() if key != "publicationApprovalStatus"}
        envelope = {"formatVersion": "1.0", "entityType": "manufacturer", "records": [approved]}
        cases = {
            "entity-prefixed file": ("manufacturer/manufacturer-fictional.json", approved, False),
            "envelope": ("manufacturer/fictional.json", envelope, False),
            "restricted": ("manufacturer/manufacturer-fictional.json",
                           {**approved, "accessClassification": "CUSTOMER_RESTRICTED"}, True),
            "unapproved": ("manufacturer/manufacturer-fictional.json", unapproved, True),
            "wrong folder": ("equipment/manufacturer-fictional.json", approved, True),
            "outside entity folder": ("manufacturer-fictional.json", approved, True),
            "unsupported file": ("manufacturer/notes.txt", approved, True),
        }
        for name, (relative, payload, rejected) in cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(payload), encoding="utf-8")
                self.assertEqual(bool(_approved_data_problems(Path(temporary))), rejected)

    def test_private_staging_and_archive_files_are_git_ignored(self):
        git = shutil.which("git")
        if git is None or subprocess.run(
            [git, "-C", str(ROOT), "rev-parse", "--is-inside-work-tree"],
            capture_output=True, check=False,
        ).returncode:
            self.skipTest("requires a Git work tree")

        def check_ignore(path: str) -> int:
            return subprocess.run(
                [git, "-C", str(ROOT), "check-ignore", "-q", "--no-index", path], check=False,
            ).returncode

        for path in (
            "private-staging/working/project-phase-2a.json",
            "staging/original/archive.csv",
            "imports/staging/working/project.csv",
            "data/crosswalk/project-names.csv",
            "imports/reports/preview-001.json",
            "private/notes.txt",
            "reports/preview.json",
            "data/approved/project/project-history.private.json",
            "preview.report.json",
            "archive-inventory.xlsx",
            "docs/manufacturer-manual.pdf",
            ".env",
        ):
            with self.subTest(ignored=path):
                self.assertEqual(check_ignore(path), 0)
        for path in (
            "data/approved/manufacturer/manufacturer-example.json",
            "data/examples/project.json",
            "imports/templates/project.csv",
            "docs/historical-import.md",
        ):
            with self.subTest(not_ignored=path):
                self.assertEqual(check_ignore(path), 1)
        tracked_but_ignored = subprocess.run(
            [git, "-C", str(ROOT), "ls-files", "-ci", "--exclude-per-directory=.gitignore"],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertEqual(tracked_but_ignored, "")

    def test_historical_import_instructions_document_safe_resume(self):
        instructions = (ROOT / "docs/historical-import.md").read_text(encoding="utf-8")
        for required in (
            "Resume an interrupted session",
            "Get-OriginalManifest",
            "Assert-OriginalUnchanged",
            "Get-NextReportPath",
            "Get-PreviewInputs",
            "NoClobber",
            "original-sha256.csv.partial",
            "Never delete, rename or edit an earlier report",
        ):
            with self.subTest(required=required):
                self.assertIn(required, instructions)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "requires Windows PowerShell")
    def test_documented_resume_detects_changed_reference_folders(self):
        blocks = _documented_powershell_blocks()
        setup = re.sub(
            r"^\$staging = .*$",
            lambda _: "$staging = $env:PF_SYNTHETIC_STAGING",
            blocks["Session setup"],
            count=1,
            flags=re.MULTILINE,
        )
        with tempfile.TemporaryDirectory() as temporary:
            staging = Path(temporary)

            def write(folder: str, record: dict) -> None:
                path = staging / folder / "extraction.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(record), encoding="utf-8")

            candidate = {
                "id": "sample-chat-001",
                "relatedExtractionIds": ["sample-cow-001"],
                "accessClassification": "PUBLIC",
            }
            write("original", candidate)
            write("working", candidate)
            write("references", {"id": "sample-cow-001", "accessClassification": "PUBLIC"})
            env = {
                **os.environ,
                "PF_SYNTHETIC_STAGING": str(staging),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ.get("PATH", "")]),
            }

            def run(*steps: str) -> str:
                script = "\n".join([setup, '$references = @("$staging\\references")', *(blocks[step] for step in steps)])
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                     base64.b64encode(script.encode("utf-16-le")).decode("ascii")],
                    cwd=ROOT, env=env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            run("Baseline", "Preview")
            report = staging / "reports" / "preview-001.json"
            preview = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(preview["summary"]["errors"], 0, preview["issues"])
            recorded = report.read_bytes()
            self.assertIn("inputs match preview-001", run("Resume check"))

            write("references", {"id": "sample-cow-002", "accessClassification": "PUBLIC"})
            self.assertIn("references, schemas or validator changed since preview-001", run("Resume check"))
            self.assertEqual(report.read_bytes(), recorded)


def _documented_powershell_blocks() -> dict[str, str]:
    """Return the historical-import PowerShell blocks keyed by their leading comment label."""
    text = (ROOT / "docs/historical-import.md").read_text(encoding="utf-8")
    blocks: dict[str, str] = {}
    for indent, body in re.findall(r"^( *)```powershell\n(.*?)^\1```", text, re.MULTILINE | re.DOTALL):
        code = "\n".join(line[len(indent):] for line in body.splitlines())
        label = re.match(r"# ([^:]+):", code)
        if label:
            blocks[label.group(1)] = code
    return blocks


if __name__ == "__main__":
    unittest.main()
