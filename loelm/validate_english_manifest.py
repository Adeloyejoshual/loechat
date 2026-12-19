"""Validate document-level English training-source and rights-review records."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

CATEGORIES = {
    "general_english", "education", "science_technology",
    "history_general_knowledge", "question_answer", "natural_dialogue",
}
REQUIRED = {
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "file_name", "content_sha256", "language_code", "source_encoding",
    "license", "permitted_use", "attribution_required", "rights_review_status",
    "rights_reviewed_by", "rights_reviewed_on", "rights_review_notes", "split",
}
APPROVED_USES = {"commercial", "permission-granted", "public-domain"}


def validate_english_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Candidate English manifest not found: {path}")
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(text.splitlines())
    if not reader.fieldnames:
        raise ValueError("Candidate English manifest is empty.")
    absent = sorted(REQUIRED - set(reader.fieldnames))
    if absent:
        raise ValueError(f"Manifest is missing columns: {', '.join(absent)}")
    rows = [{key: (value or "").strip() for key, value in row.items() if key}
            for row in reader if any((value or "").strip() for value in row.values())]
    if not rows:
        raise ValueError("Manifest has no document records; do not start training.")

    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    category_counts: Counter[str] = Counter()
    for line, row in enumerate(rows, start=2):
        where = f"CSV row {line}"
        missing = sorted(column for column in REQUIRED if not row.get(column))
        if missing:
            raise ValueError(f"{where}: missing values for {', '.join(missing)}")
        if row["language_code"].casefold() != "en":
            raise ValueError(f"{where}: candidate collection must be English-only.")
        if row["source_category"] not in CATEGORIES:
            raise ValueError(f"{where}: unsupported source_category {row['source_category']!r}.")
        if row["split"] != "train":
            raise ValueError(f"{where}: training-source manifest may contain only split=train records.")
        if row["rights_review_status"].casefold() != "approved":
            raise ValueError(f"{where}: rights must be explicitly approved before training.")
        if row["permitted_use"] not in APPROVED_USES:
            raise ValueError(f"{where}: permitted_use does not explicitly permit model training.")
        if row["attribution_required"].casefold() not in {"yes", "no"}:
            raise ValueError(f"{where}: attribution_required must be yes or no.")
        if not row["source_url"].lower().startswith("https://"):
            raise ValueError(f"{where}: source_url must use HTTPS.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.txt", row["file_name"]):
            raise ValueError(f"{where}: file_name must be a simple .txt filename.")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", row["content_sha256"]):
            raise ValueError(f"{where}: content_sha256 must be a 64-character SHA-256 hex digest.")
        try:
            date.fromisoformat(row["rights_reviewed_on"])
        except ValueError as error:
            raise ValueError(f"{where}: rights_reviewed_on must be YYYY-MM-DD.") from error
        if not row["source_revision"].strip():
            raise ValueError(f"{where}: source_revision must pin the source version.")
        if row["document_id"] in seen_ids:
            raise ValueError(f"{where}: duplicate document_id {row['document_id']!r}.")
        if row["file_name"] in seen_files:
            raise ValueError(f"{where}: duplicate file_name {row['file_name']!r}.")
        seen_ids.add(row["document_id"])
        seen_files.add(row["file_name"])
        category_counts[row["source_category"]] += 1

    return {
        "manifest": str(path),
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "documents": len(rows),
        "language": "en",
        "category_document_counts": dict(sorted(category_counts.items())),
        "rights_review_status": "approved for each listed record (self-attested manifest field)",
        "note": "Validation checks record completeness, declared eligibility, and SHA-256 format only; the downloader checks the digest against normalized UTF-8 bytes. Neither tool performs legal review or proves a licence permits training.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(validate_english_manifest(args.manifest), ensure_ascii=False, indent=2))
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"English manifest validation failed: {error}") from error


if __name__ == "__main__":
    main()
