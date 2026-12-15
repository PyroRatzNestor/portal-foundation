#!/usr/bin/env python3
"""Validate local JSON/CSV import files and print a review report."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.library.validator import validate_paths


def _data_files(path: Path) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() not in {".json", ".csv"}:
            raise ValueError("Only JSON and CSV inputs are supported in Phase 1.")
        return [path]
    if path.is_dir():
        return sorted(
            candidate for candidate in path.rglob("*")
            if candidate.is_file() and candidate.suffix.lower() in {".json", ".csv"}
        )
    raise FileNotFoundError(f"Input path does not exist: {path}")


def _write_report(path: Path, rendered: str, sources: list[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Open without truncating, then check the actual file, including symlink and hard-link aliases.
    with path.open("a", encoding="utf-8") as output:
        destination = os.fstat(output.fileno())
        if any(os.path.samestat(destination, source.stat()) for source in sources):
            raise ValueError("--report must be separate from all input and reference files.")
        output.truncate(0)
        output.write(rendered)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare a validation report for JSON/CSV records. This tool never publishes or changes records."
    )
    parser.add_argument("input", type=Path, help="JSON/CSV file or directory of import files")
    parser.add_argument(
        "--reference-data",
        type=Path,
        action="append",
        default=[],
        help="Existing local JSON/CSV file or directory used only to resolve references; may be repeated",
    )
    parser.add_argument("--report", type=Path, help="Save the JSON review report separately from input and reference files")
    parser.add_argument(
        "--mode",
        choices=["private-review", "public-export"],
        default="private-review",
        help="private-review allows restricted local records; public-export rejects unapproved or non-PUBLIC records",
    )
    parser.add_argument(
        "--public-export",
        action="store_true",
        help="Alias for --mode public-export",
    )
    args = parser.parse_args()

    try:
        inputs = _data_files(args.input)
        references: list[Path] = []
        for reference_path in args.reference_data:
            references.extend(_data_files(reference_path))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    validation_mode = "public-export" if args.public_export else args.mode
    report = validate_paths(inputs, references, validation_mode=validation_mode)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        try:
            _write_report(args.report, rendered, inputs + references)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    print(rendered, end="")
    return 1 if report["summary"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
