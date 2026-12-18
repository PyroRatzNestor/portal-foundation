"""Schema validation and review reporting for local, manual imports."""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from .screening import screen_record, withheld_values

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
COMMON_SCHEMA_ID = "https://portal-foundation.local/schemas/common.schema.json"

SCHEMA_FILES = {
    "extraction": "extraction.schema.json",
    "source-document": "source-document.schema.json",
    "project": "project.schema.json",
    "manufacturer": "manufacturer.schema.json",
    "equipment": "equipment.schema.json",
    "technical-finding": "technical-finding.schema.json",
    "verification": "verification.schema.json",
    "organization": "organization.schema.json",
    "property": "property.schema.json",
    "asset": "asset.schema.json",
    "relationship": "relationship.schema.json",
    "duplicate-group": "duplicate-group.schema.json",
}

ENTITY_ALIASES = {
    "source_document": "source-document",
    "source_documents": "source-document",
    "extractions": "extraction",
    "projects": "project",
    "manufacturers": "manufacturer",
    "equipment": "equipment",
    "technical_finding": "technical-finding",
    "technical_findings": "technical-finding",
    "verification_issue": "verification",
    "verification_issues": "verification",
    "organizations": "organization",
    "properties": "property",
    "assets": "asset",
    "relationships": "relationship",
    "duplicate_group": "duplicate-group",
    "duplicate_groups": "duplicate-group",
}

MISSING_INFORMATION = {
    "extraction": ("collection", "extractionNumber", "title", "sourceReference"),
    "source-document": ("exactFilename", "fileType", "sourceReference"),
    "project": ("name", "description"),
    "manufacturer": ("name",),
    "equipment": ("manufacturerId", "equipmentType", "modelNumber"),
    "technical-finding": ("title", "subject", "description", "sourceDocumentIds"),
    "verification": ("technicalIssue", "recommendedVerification"),
    "organization": ("name", "accessClassification"),
    "property": ("organizationId", "name"),
    "asset": ("propertyId", "equipmentId"),
}

REFERENCE_FIELDS = {
    ("extraction", "relatedExtractionIds"): "extraction",
    ("source-document", "associatedProjectIds"): "project",
    ("source-document", "relatedExtractionIds"): "extraction",
    ("source-document", "duplicateGroupId"): "duplicate-group",
    ("project", "relatedExtractionIds"): "extraction",
    ("project", "sourceDocumentIds"): "source-document",
    ("project", "equipmentIds"): "equipment",
    ("equipment", "manufacturerId"): "manufacturer",
    ("equipment", "sourceDocumentIds"): "source-document",
    ("equipment", "relatedProjectIds"): "project",
    ("technical-finding", "sourceDocumentIds"): "source-document",
    ("technical-finding", "relatedEquipmentIds"): "equipment",
    ("technical-finding", "relatedProjectIds"): "project",
    ("verification", "projectId"): "project",
    ("verification", "relevantDocumentIds"): "source-document",
    ("organization", "propertyIds"): "property",
    ("property", "organizationId"): "organization",
    ("property", "assetIds"): "asset",
    ("asset", "propertyId"): "property",
    ("asset", "equipmentId"): "equipment",
    ("asset", "sourceDocumentIds"): "source-document",
    ("relationship", "evidenceSourceIds"): "source-document",
    ("duplicate-group", "memberDocumentIds"): "source-document",
    ("duplicate-group", "controllingDocumentId"): "source-document",
}

CLASSIFICATION_LABELS = {
    "VERIFIED_SOURCE": "VERIFIED SOURCE",
    "USER_REPORTED": "USER-REPORTED",
    "HISTORICAL_RECORD": "HISTORICAL RECORD",
    "WORKING_HYPOTHESIS": "WORKING HYPOTHESIS",
    "REQUIRES_MANUFACTURER_VERIFICATION": "REQUIRES MANUFACTURER VERIFICATION",
    "SUPERSEDED_VERSION": "SUPERSEDED VERSION",
    "DUPLICATE_REVIEW": "DUPLICATE REVIEW",
    "SOURCE_ARTIFACT_MISSING": "SOURCE ARTIFACT MISSING",
    "FUTURE_PROJECT": "FUTURE PROJECT",
}

# An ID ending in one of these extensions is a filename. Other periods, such as version numbers, stay valid.
FILENAME_ID_EXTENSIONS = frozenset({
    "doc", "docx", "docm", "dot", "dotx", "odt", "rtf", "txt", "md", "pdf",
    "xls", "xlsx", "xlsm", "xlsb", "ods", "csv", "tsv", "ppt", "pptx", "odp",
    "json", "xml", "yaml", "yml", "html", "htm", "msg", "eml",
    "zip", "7z", "rar", "gz", "tar",
    "png", "jpg", "jpeg", "gif", "bmp", "tif", "tiff", "heic", "webp",
    "mp3", "mp4", "mov", "wav", "avi", "dwg", "dxf", "kml", "kmz", "shp",
})
_FILENAME_ID_PATTERN = re.compile(
    r"\.(?:" + "|".join(sorted(FILENAME_ID_EXTENSIONS)) + r")$",
    re.IGNORECASE,
)
_HISTORICAL_EXTRACTION_ID = re.compile(r"(CHAT|COW)-([0-9]{3,})")
_EXTRACTION_ID_COLLECTIONS = {"CHAT": "CHAT", "COW": "COWORK"}

# Schema rules whose messages list property names only, never the instance values.
_NAME_ONLY_VALIDATORS = {"required", "additionalProperties", "unevaluatedProperties", "dependentRequired"}


@lru_cache(maxsize=None)
def _schema_for(entity_type: str) -> dict[str, Any]:
    path = SCHEMA_DIR / SCHEMA_FILES[entity_type]
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _validator_for(entity_type: str) -> Draft202012Validator:
    schema = _schema_for(entity_type)
    common = json.loads((SCHEMA_DIR / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(
        COMMON_SCHEMA_ID,
        Resource.from_contents(common),
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())


def _entity_from_name(name: str) -> str | None:
    normalized = name.lower().replace(" ", "-")
    if normalized in SCHEMA_FILES:
        return normalized
    alias = normalized.replace("-", "_")
    if alias in ENTITY_ALIASES:
        return ENTITY_ALIASES[alias]
    return None


def _entity_from_file(path: Path) -> str | None:
    stem = path.stem.lower().replace("_", "-")
    for entity_type in sorted(SCHEMA_FILES, key=len, reverse=True):
        if stem == entity_type or stem.startswith(f"{entity_type}-"):
            return entity_type
    return _entity_from_name(stem)


def _resolve_local_schema(property_schema: dict[str, Any] | None) -> dict[str, Any]:
    """Resolve local $ref nodes so CSV values can be parsed by effective type."""
    if not property_schema:
        return {}
    if "$ref" not in property_schema:
        result = dict(property_schema)
        for combination in ("allOf", "anyOf", "oneOf"):
            alternatives = result.get(combination)
            if isinstance(alternatives, list):
                resolved = [_resolve_local_schema(item) for item in alternatives]
                types: list[str] = []
                properties: dict[str, Any] = {}
                for item in resolved:
                    item_type = item.get("type")
                    if isinstance(item_type, list):
                        types.extend(item_type)
                    elif isinstance(item_type, str):
                        types.append(item_type)
                    properties.update(item.get("properties", {}))
                if types:
                    unique_types = list(dict.fromkeys(types))
                    result["type"] = unique_types if len(unique_types) > 1 else unique_types[0]
                if properties:
                    result["properties"] = properties
        return result

    ref = property_schema["$ref"]
    if ref.startswith("common.schema.json#/"):
        fragment = ref.split("#/", 1)[1]
        common = json.loads((SCHEMA_DIR / "common.schema.json").read_text(encoding="utf-8"))
        target: Any = common
        for component in fragment.split("/"):
            target = target[component]
        resolved = dict(target)
        siblings = {key: value for key, value in property_schema.items() if key != "$ref"}
        resolved.update(siblings)
        return resolved
    raise ValueError(f"Unsupported local schema reference: {ref}")


def _parse_csv_value(value: str, property_schema: dict[str, Any], location: str) -> Any:
    resolved = _resolve_local_schema(property_schema)
    schema_type = resolved.get("type")
    types = schema_type if isinstance(schema_type, list) else [schema_type]
    if value == "":
        return None
    stripped = value.strip()
    if stripped.lower() in {"null", "none"} and "null" in types:
        return None
    if types and any(item in {"array", "object", "boolean", "integer", "number"} for item in types):
        try:
            return json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"{location}: expected JSON-encoded {schema_type}: {error.msg}") from error
    return value


def _load_csv(path: Path, entity_type: str) -> list[dict[str, Any]]:
    schema = _schema_for(entity_type)
    properties = schema.get("properties", {})
    records: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError(f"{path.name}: CSV must have a header row.")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"{path.name}: CSV contains duplicate column names.")
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"{path.name}: row {row_number} has more values than header columns.")
            if not row or all(value in (None, "") for value in row.values()):
                continue
            record: dict[str, Any] = {}
            for key, value in row.items():
                if key is None:
                    continue
                if value in (None, ""):
                    continue
                if key not in properties:
                    record[key] = value
                    continue
                record[key] = _parse_csv_value(
                    value,
                    properties[key],
                    f"{path.name}: row {row_number}, column {key}",
                )
            records.append(record)
    return records


def _load_json(path: Path, inferred_type: str | None) -> tuple[str | None, list[dict[str, Any]], str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        return inferred_type, [], f"Invalid JSON: {error}"

    entity_type = inferred_type
    if isinstance(payload, dict) and "records" in payload:
        declared_type = _entity_from_name(str(payload.get("entityType", "")))
        if declared_type is None:
            return None, [], "Import envelope requires a supported entityType."
        entity_type = declared_type
        version = payload.get("formatVersion")
        if not isinstance(version, str) or not re.fullmatch(r"[1-9][0-9]*\.[0-9]+", version):
            return entity_type, [], "Import envelope requires formatVersion in major.minor form."
        if version.split(".", 1)[0] != "1":
            return entity_type, [], f"Unsupported formatVersion {version!r}; this validator supports major version 1."
        records = payload["records"]
    else:
        records = payload if isinstance(payload, list) else [payload]

    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        return entity_type, [], "JSON input must contain an object, an array of objects, or an envelope with records."
    return entity_type, records, None


def _issue(severity: str, path: str, record_id: str | None, message: str) -> dict[str, Any]:
    return {
        "severity": severity,
        "path": path,
        "recordId": record_id,
        "message": message,
    }


def _path_string(parts: Any) -> str:
    return "$" + "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in parts)


def _entity_type_value(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return _entity_from_name(value)


def validate_paths(
    input_paths: list[Path],
    reference_paths: list[Path] | None = None,
    validation_mode: str = "private-review",
    public_export: bool | None = None,
) -> dict[str, Any]:
    """Validate local JSON/CSV inputs and return a report without modifying files."""
    if public_export is True:
        validation_mode = "public-export"
    if validation_mode not in {"private-review", "public-export"}:
        raise ValueError("validation_mode must be 'private-review' or 'public-export'")
    issues: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    all_paths = [(path, False) for path in input_paths]
    all_paths.extend((path, True) for path in (reference_paths or []))

    for path, is_reference in all_paths:
        if not path.is_file() or path.suffix.lower() not in {".json", ".csv"}:
            continue
        inferred_type = _entity_from_file(path)
        if path.suffix.lower() == ".csv":
            if inferred_type is None:
                issues.append(_issue("error", str(path), None, "Could not infer entity type from CSV filename."))
                continue
            try:
                loaded = _load_csv(path, inferred_type)
                load_error = None
            except (OSError, UnicodeDecodeError, ValueError, csv.Error) as error:
                loaded, load_error = [], str(error)
        else:
            try:
                inferred_type, loaded, load_error = _load_json(path, inferred_type)
            except OSError as error:
                loaded, load_error = [], str(error)
        if load_error:
            issues.append(_issue("error", str(path), None, load_error))
            continue
        if inferred_type is None:
            issues.append(_issue(
                "error",
                str(path),
                None,
                "Could not infer entity type; use an entity-prefixed filename or a JSON envelope with entityType.",
            ))
            continue
        for index, record in enumerate(loaded):
            record_path = f"{path}#{index + 1}"
            records.append({
                "entityType": inferred_type,
                "record": record,
                "path": record_path,
                "isReference": is_reference,
            })

    ids_by_type: dict[str, set[str]] = defaultdict(set)
    ids_global: dict[str, dict[str, Any]] = {}
    security_findings: list[dict[str, Any]] = []
    withheld: set[str] = set()
    for entry in records:
        entity_type = entry["entityType"]
        record = entry["record"]
        path = entry["path"]
        record_id = record.get("id") if isinstance(record.get("id"), str) else None
        findings = screen_record(record)
        record_withheld = withheld_values(record, findings)
        withheld.update(record_withheld)
        validator = _validator_for(entity_type)
        validation_record = dict(record)
        validation_record.pop("publicationApproved", None)
        validation_record.pop("publicationApproval", None)
        validation_record.pop("publicationApprovalStatus", None)
        for error in sorted(validator.iter_errors(validation_record), key=lambda item: list(item.absolute_path)):
            message = error.message
            if error.validator not in _NAME_ONLY_VALIDATORS and _mentions_withheld(error.instance, record_withheld):
                message = (
                    f"Schema rule '{error.validator}' failed; the value is withheld from this report "
                    "because screening flagged it as potentially sensitive."
                )
            issues.append(_issue(
                "error",
                f"{path}{_path_string(error.absolute_path)}",
                record_id,
                message,
            ))
        if record_id is not None:
            if record_id in ids_global:
                first = ids_global[record_id]
                issues.append(_issue(
                    "error",
                    f"{path}$.id",
                    record_id,
                    f"Duplicate stable ID; first defined in {first['path']} ({first['entityType']}).",
                ))
            else:
                ids_global[record_id] = entry
            ids_by_type[entity_type].add(record_id)
            if _is_filename_id(record_id, record.get("exactFilename")):
                issues.append(_issue(
                    "error",
                    f"{path}$.id",
                    record_id,
                    "A filename must not be used as the stable record ID; keep filenames in exactFilename.",
                ))
            if entity_type == "extraction":
                conflicts = _extraction_numbering_conflicts(record_id, record)
                if conflicts:
                    issues.append(_issue(
                        "warning",
                        f"{path}$.id",
                        record_id,
                        f"The ID's Chat/CoWork numbering disagrees with {' and '.join(conflicts)}. "
                        "Confirm against the source; never renumber or merge Chat and CoWork sequences.",
                    ))
        status = record.get("verificationStatus")
        if isinstance(status, dict):
            code = status.get("sourceClassification")
            label = status.get("sourceClassificationLabel")
            if code in CLASSIFICATION_LABELS and CLASSIFICATION_LABELS[code] != label:
                issues.append(_issue(
                    "error",
                    f"{path}$.verificationStatus.sourceClassificationLabel",
                    record_id,
                    f"Label does not match normalized sourceClassification {code}.",
                ))
            if (
                entity_type == "technical-finding"
                and record.get("findingType") == "CONFIRMED_FINDING"
                and status.get("technicalApprovalStatus") != "APPROVED"
            ):
                issues.append(_issue(
                    "error",
                    f"{path}$.verificationStatus.technicalApprovalStatus",
                    record_id,
                    "CONFIRMED_FINDING requires explicit technical approval; source inspection alone is insufficient.",
                ))
        elif entity_type == "technical-finding" and record.get("findingType") == "CONFIRMED_FINDING":
            issues.append(_issue(
                "error",
                f"{path}$.verificationStatus",
                record_id,
                "CONFIRMED_FINDING requires explicit technical approval status.",
            ))
        access = record.get("accessClassification")
        if access and access != "PUBLIC" and not entry["isReference"]:
            issues.append(_issue(
                "warning",
                f"{path}$.accessClassification",
                record_id,
                "Non-PUBLIC data must not be committed to this public repository; handle it in secure local storage.",
            ))
        if validation_mode == "public-export" and not entry["isReference"]:
            if access != "PUBLIC":
                issues.append(_issue(
                    "error",
                    f"{path}$.accessClassification",
                    record_id,
                    "Public export rejected: accessClassification must be explicitly PUBLIC.",
                ))
            approved, signalled = _publication_approval(record)
            if not approved:
                message = "Public export rejected: explicit publication approval is required."
                if signalled:
                    message += (
                        " Every publication approval field present must be true or APPROVED;"
                        " false, null, pending, rejected, or unrecognized values block export."
                    )
                issues.append(_issue(
                    "error",
                    f"{path}$.publicationApproved",
                    record_id,
                    message,
                ))
        if not entry["isReference"]:
            for finding in findings:
                field_path = _path_string(finding.path)
                blocks = finding.blocking and validation_mode == "public-export"
                if finding.blocking:
                    suffix = (
                        " Public export is blocked until it is removed."
                        if blocks else " This would block public export."
                    )
                else:
                    suffix = " Flagged for human review; not blocking on its own."
                security_issue = _issue(
                    "error" if blocks else "warning",
                    f"{path}{field_path}",
                    record_id,
                    finding.reason + suffix,
                )
                security_issue.update({
                    "fieldPath": field_path,
                    "category": finding.category,
                    "blocksPublicExport": finding.blocking,
                    "recommendedAction": finding.recommended_action,
                })
                issues.append(security_issue)
                security_findings.append(security_issue)
        if not entry["isReference"]:
            for field in MISSING_INFORMATION.get(entity_type, ()):
                if record.get(field) in (None, "", []):
                    issues.append(_issue(
                        "warning",
                        f"{path}$.{field}",
                        record_id,
                        "Recommended information is missing; leave unknown values blank rather than inventing them.",
                    ))

    for entry in records:
        if entry["isReference"]:
            continue
        entity_type = entry["entityType"]
        record = entry["record"]
        record_id = record.get("id") if isinstance(record.get("id"), str) else None
        for (source_type, field), target_type in REFERENCE_FIELDS.items():
            if source_type != entity_type:
                continue
            value = record.get(field)
            if value is None:
                continue
            references = value if isinstance(value, list) else [value]
            for reference_id in references:
                if not isinstance(reference_id, str):
                    continue
                if reference_id not in ids_by_type[target_type]:
                    issues.append(_issue(
                        "error",
                        f"{entry['path']}$.{field}",
                        record_id,
                        f"Missing {target_type} reference {reference_id!r}.",
                    ))
        if entity_type == "relationship":
            for type_field, id_field in (
                ("sourceEntityType", "sourceEntityId"),
                ("targetEntityType", "targetEntityId"),
            ):
                target_type = _entity_type_value(record.get(type_field))
                target_id = record.get(id_field)
                if target_type and isinstance(target_id, str) and target_id not in ids_by_type[target_type]:
                    issues.append(_issue(
                        "error",
                        f"{entry['path']}$.{id_field}",
                        record_id,
                        f"Missing {target_type} reference {target_id!r} declared by {type_field}.",
                    ))
        if entity_type == "duplicate-group":
            controlling_id = record.get("controllingDocumentId")
            members = record.get("memberDocumentIds", [])
            if controlling_id and controlling_id not in members:
                issues.append(_issue(
                    "error",
                    f"{entry['path']}$.controllingDocumentId",
                    record_id,
                    "The controlling document must be a member of this duplicate group.",
                ))
            if controlling_id and record.get("reviewStatus") != "CONFIRMED_DUPLICATE":
                issues.append(_issue(
                    "error",
                    f"{entry['path']}$.controllingDocumentId",
                    record_id,
                    "A controlling document may be set only after duplicate review is confirmed.",
                ))

    duplicate_candidates = _find_duplicate_candidates(records, issues)
    navigation = _derived_extraction_navigation(records, ids_by_type["extraction"])
    _withhold_from_report(issues, duplicate_candidates, withheld, navigation)
    counts: dict[str, int] = defaultdict(int)
    for entry in records:
        if not entry["isReference"]:
            counts[entry["entityType"]] += 1
    error_count = sum(item["severity"] == "error" for item in issues)
    blocking_findings = sum(item["blocksPublicExport"] for item in security_findings)
    return {
        "reportVersion": "1.1",
        "accepted": False,
        "validationMode": validation_mode,
        "publicExportEligible": (
            validation_mode == "public-export"
            and error_count == 0
            and not duplicate_candidates
            and blocking_findings == 0
        ),
        "humanReviewRequired": True,
        "summary": {
            "inputRecords": sum(counts.values()),
            "recordsByType": dict(sorted(counts.items())),
            "errors": error_count,
            "warnings": sum(item["severity"] == "warning" for item in issues),
            "securityFindings": len(security_findings),
            "blockingSecurityFindings": blocking_findings,
        },
        "issues": issues,
        "duplicateCandidates": duplicate_candidates,
        "securityFindings": security_findings,
        "derivedNavigation": {
            "basis": "DERIVED_NAVIGATION",
            "note": (
                "Computed from source-recorded links for navigation only. Derived entries are not "
                "historical claims; never write them back to records or create relationship records from them."
            ),
            "relatedExtractionIds": navigation,
        },
        "notes": [
            "This is a review report only. No records were accepted, published, changed, or deleted.",
            "Historical archive totals and identities are not inferred from this import.",
            "Sensitive-content screening is conservative and pattern-based; it cannot identify every form of "
            "confidential information. Flagged values are withheld from this report.",
            "publicExportEligible does not mean human security review has been completed; a human reviewer "
            "must still approve every public release.",
        ],
    }


def _is_filename_id(record_id: str, exact_filename: Any) -> bool:
    if isinstance(exact_filename, str) and record_id.casefold() == exact_filename.casefold():
        return True
    return bool(_FILENAME_ID_PATTERN.search(record_id))


def _extraction_numbering_conflicts(record_id: str, record: dict[str, Any]) -> list[str]:
    """Name fields that contradict a CHAT-### or COW-### ID; unknown (null) values do not conflict."""
    match = _HISTORICAL_EXTRACTION_ID.fullmatch(record_id)
    if not match:
        return []
    prefix, number = match.groups()
    conflicts: list[str] = []
    collection = record.get("collection")
    if collection is not None and collection != _EXTRACTION_ID_COLLECTIONS[prefix]:
        conflicts.append("collection")
    extraction_number = record.get("extractionNumber")
    if extraction_number is not None and extraction_number != number:
        conflicts.append("extractionNumber")
    return conflicts


def _derived_extraction_navigation(
    records: list[dict[str, Any]],
    extraction_ids: set[str],
) -> dict[str, Any]:
    """Derive inbound and one-way views of input relatedExtractionIds without changing any record."""
    recorded: dict[str, set[str]] = defaultdict(set)
    input_links: set[tuple[str, str]] = set()
    for entry in records:
        record = entry["record"]
        source_id = record.get("id")
        links = record.get("relatedExtractionIds")
        if entry["entityType"] != "extraction" or not isinstance(source_id, str) or not isinstance(links, list):
            continue
        for target_id in links:
            if isinstance(target_id, str):
                recorded[source_id].add(target_id)
                if not entry["isReference"]:
                    input_links.add((source_id, target_id))
    inbound: dict[str, list[str]] = defaultdict(list)
    for source_id, target_id in sorted(input_links):
        inbound[target_id].append(source_id)
    return {
        "sourceRecordedLinks": len(input_links),
        "inbound": [
            {"extractionId": target_id, "inboundFromIds": source_ids}
            for target_id, source_ids in sorted(inbound.items())
        ],
        "oneWayLinks": [
            {"sourceExtractionId": source_id, "targetExtractionId": target_id}
            for source_id, target_id in sorted(input_links)
            if source_id != target_id
            and target_id in extraction_ids
            and source_id not in recorded.get(target_id, set())
        ],
    }


def _publication_approval(record: dict[str, Any]) -> tuple[bool, bool]:
    """Return (approved, any approval field present); every present signal must be positive."""
    signals: list[bool] = []
    if "publicationApproved" in record:
        signals.append(record["publicationApproved"] is True)
    if "publicationApprovalStatus" in record:
        signals.append(record["publicationApprovalStatus"] == "APPROVED")
    if "publicationApproval" in record:
        approval = record["publicationApproval"]
        if isinstance(approval, dict):
            nested: list[bool] = []
            if "approved" in approval:
                nested.append(approval["approved"] is True)
            if "status" in approval:
                nested.append(approval["status"] == "APPROVED")
            signals.append(bool(nested) and all(nested))
        else:
            signals.append(approval is True)
    return bool(signals) and all(signals), bool(signals)


def _mentions_withheld(instance: Any, withheld: set[str]) -> bool:
    if not withheld or instance is None or isinstance(instance, bool):
        return False
    if isinstance(instance, str):
        return instance in withheld
    if isinstance(instance, (int, float)):
        return str(instance) in withheld
    if isinstance(instance, dict):
        return any(
            key in withheld or _mentions_withheld(value, withheld)
            for key, value in instance.items()
        )
    if isinstance(instance, list):
        return any(_mentions_withheld(value, withheld) for value in instance)
    return False


def _withhold_from_report(
    issues: list[dict[str, Any]],
    duplicate_candidates: list[dict[str, Any]],
    withheld: set[str],
    navigation: dict[str, Any] | None = None,
) -> None:
    """Replace any flagged value that would otherwise be echoed in report text or identifiers."""
    if not withheld:
        return
    variants = sorted(
        {
            form
            for value in withheld
            if len(value) >= 4
            for form in (value, json.dumps(value, ensure_ascii=False)[1:-1], repr(value)[1:-1])
        },
        key=len,
        reverse=True,
    )

    def scrub(text: str) -> str:
        for variant in variants:
            text = text.replace(variant, "[WITHHELD]")
        return text

    for issue in issues:
        for field in ("message", "path", "fieldPath"):
            if isinstance(issue.get(field), str):
                issue[field] = scrub(issue[field])
        if issue.get("recordId") in withheld:
            issue["recordId"] = "[WITHHELD]"
    for candidate in duplicate_candidates:
        candidate["documentIds"] = [
            "[WITHHELD]" if document_id in withheld else document_id
            for document_id in candidate["documentIds"]
        ]
    if navigation:
        for item in navigation["inbound"]:
            if item["extractionId"] in withheld:
                item["extractionId"] = "[WITHHELD]"
            item["inboundFromIds"] = [
                "[WITHHELD]" if source_id in withheld else source_id
                for source_id in item["inboundFromIds"]
            ]
        for link in navigation["oneWayLinks"]:
            for field in ("sourceExtractionId", "targetExtractionId"):
                if link[field] in withheld:
                    link[field] = "[WITHHELD]"


def _find_duplicate_candidates(
    records: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    documents = [
        entry for entry in records
        if entry["entityType"] == "source-document"
        and isinstance(entry["record"].get("id"), str)
    ]
    candidates: list[dict[str, Any]] = []
    comparisons = (
        ("contentSha256", "Exact binary SHA-256 match"),
        ("normalizedContentSha256", "Normalized-content SHA-256 match; confirm normalization method"),
        ("exactFilename", "Same exact filename; filename alone does not establish a duplicate"),
    )
    for index, left in enumerate(documents):
        for right in documents[index + 1:]:
            if left["isReference"] and right["isReference"]:
                continue
            left_record = left["record"]
            right_record = right["record"]
            left_id, right_id = left_record["id"], right_record["id"]
            comparisons_found: list[str] = []
            for field, description in comparisons:
                value = left_record.get(field)
                if value and value == right_record.get(field):
                    comparisons_found.append(description)
            left_size, right_size = left_record.get("fileSizeBytes"), right_record.get("fileSizeBytes")
            left_hash, right_hash = left_record.get("contentSha256"), right_record.get("contentSha256")
            if left_size is not None and left_size == right_size and left_hash and right_hash and left_hash != right_hash:
                comparisons_found.append("Same file size with different binary hashes; review as distinct content or alternate representation")
            if not comparisons_found:
                continue
            candidates.append({
                "documentIds": [left_id, right_id],
                "evidence": comparisons_found,
                "reviewRequired": True,
            })
            issues.append(_issue(
                "warning",
                f"{right['path']}$.id",
                right_id,
                f"Possible duplicate/revision relationship with source document {left_id!r}; review manually.",
            ))
    return candidates
