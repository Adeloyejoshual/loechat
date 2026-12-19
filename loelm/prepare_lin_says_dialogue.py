"""Export human-approved English dialogue rows from a pinned Lin Says JSONL file.

This is deliberately fail-closed: a pending or incomplete rights review prevents
any corpus or training manifest from being written.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

try:
    from .validate_english_manifest import validate_rights_evidence
except ImportError:
    from validate_english_manifest import validate_rights_evidence

QUEUE_REQUIRED = {
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "source_file", "source_file_sha256", "record_sha256",
    "language_code", "level", "topic", "reviewed_license", "permitted_use",
    "attribution_required", "rights_review_status", "rights_reviewed_by",
    "rights_reviewed_on", "rights_review_notes",
}
APPROVED_USES = {"commercial", "permission-granted", "public-domain"}
LEVELS = {"beginner", "intermediate", "advanced"}
MANIFEST_FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "file_name", "content_sha256", "language_code",
    "source_encoding", "license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
    "rights_review_notes", "split", "notes",
]


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _read_queue(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Review queue is empty.")
        missing = sorted(QUEUE_REQUIRED - set(reader.fieldnames))
        if missing:
            raise ValueError(f"Review queue is missing columns: {', '.join(missing)}")
        rows = [
            {key: (value or "").strip() for key, value in row.items() if key}
            for row in reader if any((value or "").strip() for value in row.values())
        ]
    if not rows:
        raise ValueError("Review queue has no records.")
    return rows


def _parse_source(raw: bytes, rows: list[dict[str, str]],
                  allow_filtered_source: bool = False) -> dict[str, tuple[bytes, dict[str, Any]]]:
    expected_file_hashes = {row["source_file_sha256"].lower() for row in rows}
    if len(expected_file_hashes) != 1 or not re.fullmatch(r"[a-f0-9]{64}", next(iter(expected_file_hashes), "")):
        raise ValueError("Queue rows must pin one valid upstream source_file_sha256.")
    actual_file_hash = sha256_bytes(raw)
    expected_file_hash = next(iter(expected_file_hashes))
    if not allow_filtered_source and actual_file_hash != expected_file_hash:
        raise ValueError(
            f"Source file SHA-256 mismatch: expected {expected_file_hash}, got {actual_file_hash}."
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("Source JSONL must be UTF-8.") from error
    records: dict[str, tuple[bytes, dict[str, Any]]] = {}
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid source JSON at line {line_number}.") from error
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            continue
        if record_id in records:
            raise ValueError(f"Duplicate source document_id {record_id!r}.")
        records[record_id] = (line.encode("utf-8"), record)
    return records


def _validate_approval(row: dict[str, str], where: str) -> None:
    if row["rights_review_status"].casefold() != "approved":
        raise ValueError(f"{where}: rights_review_status must be approved before export.")
    for field in ("reviewed_license", "permitted_use", "rights_reviewed_by",
                  "rights_reviewed_on", "rights_review_notes"):
        if not row.get(field):
            raise ValueError(f"{where}: human review must fill {field}.")
    if row["permitted_use"] not in APPROVED_USES:
        raise ValueError(f"{where}: unsupported permitted_use {row['permitted_use']!r}.")
    if row["attribution_required"].casefold() not in {"yes", "no"}:
        raise ValueError(f"{where}: attribution_required must be yes or no after review.")
    try:
        reviewed_on = date.fromisoformat(row["rights_reviewed_on"])
    except ValueError as error:
        raise ValueError(f"{where}: rights_reviewed_on must be YYYY-MM-DD.") from error
    if reviewed_on > date.today():
        raise ValueError(f"{where}: rights_reviewed_on cannot be in the future.")
    validate_rights_evidence({**row, "license": row["reviewed_license"]}, where)


def _render_text(record: dict[str, Any], where: str) -> bytes:
    utterances = record.get("lines")
    if not isinstance(utterances, list) or not utterances:
        raise ValueError(f"{where}: source record has no dialogue lines.")
    result = [f"<|document id={record['id']}|>"]
    for index, utterance in enumerate(utterances, 1):
        if not isinstance(utterance, dict):
            raise ValueError(f"{where}: malformed utterance {index}.")
        speaker = utterance.get("speaker")
        english = utterance.get("en")
        if not isinstance(speaker, str) or not speaker.strip():
            raise ValueError(f"{where}: utterance {index} has no speaker.")
        if not isinstance(english, str) or not english.strip():
            raise ValueError(f"{where}: utterance {index} has no English text.")
        if "\n" in speaker or "\r" in speaker:
            raise ValueError(f"{where}: invalid speaker label in utterance {index}.")
        result.append(f"{speaker.strip()}: {' '.join(english.split())}")
    return ("\n\n".join(result) + "\n").encode("utf-8")


def prepare_approved_dialogue(source_jsonl: Path, review_queue: Path,
                              output_dir: Path, manifest_path: Path,
                              allow_filtered_source: bool = False) -> dict[str, Any]:
    rows = _read_queue(review_queue)
    # A review queue is one frozen source slice, never a blend of changing upstream files.
    for field in ("dataset_name", "source_revision", "source_file", "source_file_sha256"):
        if len({row[field] for row in rows}) != 1:
            raise ValueError(f"Review queue must pin one consistent {field}.")
    # Validate every approval and every source record before touching output paths.
    seen_ids: set[str] = set()
    for line_number, row in enumerate(rows, 2):
        where = f"Review queue row {line_number} ({row.get('document_id', '?')})"
        if row.get("rights_review_status", "").casefold() != "approved":
            raise ValueError(f"{where}: rights_review_status must be approved before export.")
        missing = sorted(field for field in QUEUE_REQUIRED if not row.get(field))
        if missing:
            raise ValueError(f"{where}: missing values for {', '.join(missing)}.")
        _validate_approval(row, where)
        if row["document_id"] in seen_ids:
            raise ValueError(f"{where}: duplicate document_id.")
        seen_ids.add(row["document_id"])
        if row["language_code"].casefold() != "en":
            raise ValueError(f"{where}: only English dialogue is permitted.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", row["document_id"]):
            raise ValueError(f"{where}: document_id is not safe for a text filename or boundary marker.")
        if row["source_category"] != "natural_dialogue":
            raise ValueError(f"{where}: expected source_category=natural_dialogue.")
        if row["level"] not in LEVELS:
            raise ValueError(f"{where}: unsupported proficiency level.")
        if not row["source_url"].startswith("https://"):
            raise ValueError(f"{where}: source_url must use HTTPS.")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", row["record_sha256"]):
            raise ValueError(f"{where}: invalid record_sha256.")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", row["source_revision"]):
            raise ValueError(f"{where}: source_revision must be a pinned Git commit SHA.")

    raw = source_jsonl.read_bytes()
    source_records = _parse_source(raw, rows, allow_filtered_source=allow_filtered_source)
    if allow_filtered_source and set(source_records) != seen_ids:
        extra = sorted(set(source_records) - seen_ids)
        missing = sorted(seen_ids - set(source_records))
        raise ValueError(
            "Filtered input must contain exactly the reviewed queue IDs "
            f"(extra={extra[:5]}, missing={missing[:5]})."
        )
    approved = []
    for line_number, row in enumerate(rows, 2):
        where = f"Review queue row {line_number} ({row['document_id']})"
        source = source_records.get(row["document_id"])
        if source is None:
            raise ValueError(f"{where}: source record is missing from pinned JSONL.")
        raw_record, record = source
        if sha256_bytes(raw_record) != row["record_sha256"].lower():
            raise ValueError(f"{where}: record SHA-256 does not match the source JSONL.")
        if record.get("url") != row["source_url"]:
            raise ValueError(f"{where}: source URL does not match the record.")
        if record.get("topic") != row["topic"] or record.get("level") != row["level"]:
            raise ValueError(f"{where}: topic/level does not match the source record.")
        text = _render_text(record, where)
        approved.append((row, record, text, raw_record))

    topics = Counter(row["topic"] for row, *_ in approved)
    levels = Counter(row["level"] for row, *_ in approved)
    if len(topics) < 2 or len(levels) < 2:
        raise ValueError("Approved dialogue subset is too narrow; retain at least two topics and two levels.")
    output_dir = output_dir.expanduser()
    manifest_path = manifest_path.expanduser()
    if output_dir.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite existing output directory or manifest.")
    if output_dir.resolve() == manifest_path.resolve():
        raise ValueError("Output directory and manifest path must be different.")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".loelm-dialogue-", dir=output_dir.parent))
    staged_docs = stage / "documents"
    staged_docs.mkdir()
    staged_manifest = stage / "manifest.csv"
    manifest_rows = []
    try:
        for row, record, text, raw_record in approved:
            file_name = f"{record['id']}.txt"
            (staged_docs / file_name).write_bytes(text)
            notes = (
                f"Scripted dialogue; topic={row['topic']}; level={row['level']}; "
                f"upstream_source_file_sha256={row['source_file_sha256']}; "
                f"input_jsonl_sha256={sha256_bytes(raw)}; "
                f"source_record_sha256={sha256_bytes(raw_record)}; "
                f"Attribution: Lin Says, Everyday English Conversations, {row['source_url']}; "
                "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). "
                "Changes: English-only extraction and speaker-label text formatting; preserve this attribution."
            )
            manifest_rows.append({
                "dataset_name": row["dataset_name"], "document_id": row["document_id"],
                "source_category": row["source_category"], "source_url": row["source_url"],
                "source_revision": row["source_revision"], "file_name": file_name,
                "content_sha256": sha256_bytes(text), "language_code": "en",
                "source_encoding": "utf-8", "license": row["reviewed_license"],
                "permitted_use": row["permitted_use"],
                "attribution_required": row["attribution_required"].casefold(),
                "rights_review_status": "approved",
                "rights_reviewed_by": row["rights_reviewed_by"],
                "rights_reviewed_on": row["rights_reviewed_on"],
                "rights_review_notes": row["rights_review_notes"], "split": "train", "notes": notes,
            })
        with staged_manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            writer.writerows(manifest_rows)
        # Publish only after every source row and output has passed validation.
        os.replace(staged_docs, output_dir)
        try:
            os.replace(staged_manifest, manifest_path)
        except Exception:
            shutil.rmtree(output_dir, ignore_errors=True)
            raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    return {
        "documents": len(approved), "utterances": sum(len(r[1]["lines"]) for r in approved),
        "topics": dict(sorted(topics.items())), "levels": dict(sorted(levels.items())),
        "input_jsonl_sha256": sha256_bytes(raw),
        "upstream_source_file_sha256": next(iter({row['source_file_sha256'].lower() for row in rows})),
        "filtered_input": allow_filtered_source,
        "manifest": str(manifest_path),
        "documents_dir": str(output_dir),
        "note": "Exported only after per-record human review fields were approved. Preserve all source attribution obligations.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-jsonl", type=Path, required=True)
    parser.add_argument("--review-queue", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--allow-filtered-source", action="store_true",
        help=("accept an input JSONL containing exactly the approved queue IDs; "
              "each source record hash and metadata is still verified"),
    )
    args = parser.parse_args()
    try:
        report = prepare_approved_dialogue(
            args.source_jsonl, args.review_queue, args.output_dir, args.manifest,
            allow_filtered_source=args.allow_filtered_source,
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"Dialogue preparation failed: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
