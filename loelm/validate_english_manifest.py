"""Validate document-level English training-source and rights-review records."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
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
UNRESOLVED_RE = re.compile(
    r"\b(?:pending|unverified|not\s+(?:independently\s+)?verified|"
    r"not\s+confirmed|not\s+cleared|not\s+final|conditional|"
    r"subject\s+to|must\s+be\s+verified|incomplete|partial\s+content|"
    r"not\s+(?:the\s+)?public[-\s]domain|no\s+public[-\s]domain\s+claim)\b",
    re.IGNORECASE,
)
EVIDENCE_LINE_PATTERNS = {
    "license": re.compile(r"(?im)^\s*license verification:\s*verified;\s*scope=(?:document|edition|chapter);\s*evidence=https://\S+\s*$"),
    "content": re.compile(r"(?im)^\s*content completeness:\s*complete;\s*evidence=https://\S+\s*$"),
    "third_party": re.compile(r"(?im)^\s*third-party rights:\s*(?:none|cleared);\s*evidence=https://\S+\s*$"),
    "attribution": re.compile(r"(?im)^\s*attribution verification:\s*verified;\s*evidence=https://\S+\s*$"),
    "commercial": re.compile(r"(?im)^\s*commercial training use:\s*permitted;\s*evidence=https://\S+\s*$"),
    "permission": re.compile(r"(?im)^\s*permission grant reference:\s*https://\S+\s*$"),
}


def validate_rights_evidence(row: dict[str, str], where: str) -> None:
    """Require explicit, per-document evidence fields; an approved flag is insufficient."""
    license_text = row["license"].strip()
    notes = row["rights_review_notes"].strip()
    combined = f"{license_text}\n{notes}\n{row.get('notes', '')}"
    if UNRESOLVED_RE.search(combined):
        raise ValueError(f"{where}: unresolved rights or completeness language remains.")
    for key in ("license", "content", "third_party", "attribution"):
        if not EVIDENCE_LINE_PATTERNS[key].search(notes):
            raise ValueError(f"{where}: missing explicit {key} verification evidence.")
    if row["permitted_use"] == "commercial":
        if not EVIDENCE_LINE_PATTERNS["commercial"].search(notes):
            raise ValueError(f"{where}: commercial training permission lacks document-level evidence.")
    elif row["permitted_use"] == "permission-granted":
        if not EVIDENCE_LINE_PATTERNS["permission"].search(notes):
            raise ValueError(f"{where}: permission-granted requires a separate grant reference.")
    elif row["permitted_use"] == "public-domain":
        license_lower = license_text.casefold()
        if not any(term in license_lower for term in ("public domain", "cc0", "cc-zero")):
            raise ValueError(f"{where}: public-domain use conflicts with the recorded license.")


def validate_english_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Candidate English manifest not found: {path}")
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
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
        reviewer_name = row["rights_reviewed_by"].casefold()
        if any(marker in reviewer_name for marker in ("not provided", "unknown", "anonymous", "human reviewer")):
            raise ValueError(f"{where}: rights reviewer must be individually identifiable.")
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
            reviewed_on = date.fromisoformat(row["rights_reviewed_on"])
        except ValueError as error:
            raise ValueError(f"{where}: rights_reviewed_on must be YYYY-MM-DD.") from error
        if reviewed_on > date.today():
            raise ValueError(f"{where}: rights_reviewed_on cannot be in the future.")
        validate_rights_evidence(row, where)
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
