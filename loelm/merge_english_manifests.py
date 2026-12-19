"""Merge prepared, validated English source manifests into a candidate bundle.

This is a local-only packaging step: it acquires no data and makes no rights
judgments. Each input manifest and its prepared text files must already exist.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

try:
    from .validate_english_manifest import validate_english_manifest
except ImportError:
    from validate_english_manifest import validate_english_manifest

MANIFEST_FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "file_name", "content_sha256", "language_code",
    "source_encoding", "license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
    "rights_review_notes", "split", "notes",
]


def _read_rows(path: Path) -> list[dict[str, str]]:
    validate_english_manifest(path)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [{key: (value or "").strip() for key, value in row.items()}
                for row in csv.DictReader(handle)]


def merge_manifests(base_manifest: Path, base_documents: Path,
                    sources: list[tuple[Path, Path]], output_manifest: Path,
                    output_documents: Path) -> dict[str, Any]:
    if not sources:
        raise ValueError("Provide at least one additional source manifest.")
    output_manifest, output_documents = output_manifest.expanduser(), output_documents.expanduser()
    if output_manifest.exists() or output_documents.exists():
        raise FileExistsError("Refusing to overwrite an existing merged manifest or document directory.")

    inputs = [(base_manifest, base_documents), *sources]
    all_rows: list[tuple[dict[str, str], Path]] = []
    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    for manifest_path, document_dir in inputs:
        for row in _read_rows(manifest_path):
            if row["document_id"] in seen_ids:
                raise ValueError(f"Duplicate document_id across manifests: {row['document_id']}")
            seen_ids.add(row["document_id"])
            source_path = document_dir / row["file_name"]
            if not source_path.is_file():
                raise FileNotFoundError(f"Prepared source text is missing: {source_path}")
            raw = source_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != row["content_sha256"].lower():
                raise ValueError(f"Prepared text SHA-256 mismatch: {source_path}")
            stem = re.sub(r"[^A-Za-z0-9._-]+", "-", row["dataset_name"]).strip("-._")
            doc_id = re.sub(r"[^A-Za-z0-9._-]+", "-", row["document_id"]).strip("-._")
            if not stem or not doc_id:
                raise ValueError("Could not make a safe merged filename from source metadata.")
            row = dict(row)
            row["file_name"] = f"{stem[:48]}-{doc_id[:120]}.txt"
            if row["file_name"] in seen_files:
                raise ValueError(f"Duplicate output filename: {row['file_name']}")
            seen_files.add(row["file_name"])
            all_rows.append((row, source_path))

    output_documents.parent.mkdir(parents=True, exist_ok=True)
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".english-merge-", dir=output_documents.parent))
    staged_documents = stage / "documents"
    staged_documents.mkdir()
    staged_manifest = stage / "manifest.csv"
    try:
        merged_rows = []
        for row, source_path in all_rows:
            shutil.copyfile(source_path, staged_documents / row["file_name"])
            merged_rows.append(row)
        with staged_manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(merged_rows)
        validate_english_manifest(staged_manifest)
        os.replace(staged_documents, output_documents)
        try:
            os.replace(staged_manifest, output_manifest)
        except Exception:
            shutil.rmtree(output_documents, ignore_errors=True)
            raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return {
        "documents": len(all_rows),
        "source_count": len({row["dataset_name"] for row, _ in all_rows}),
        "manifest": str(output_manifest),
        "documents_dir": str(output_documents),
        "manifest_sha256": hashlib.sha256(output_manifest.read_bytes()).hexdigest(),
        "note": "Merged validated declarations and verified prepared-text hashes; this is not a legal or corpus-balance approval.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-manifest", type=Path, required=True)
    parser.add_argument("--base-documents", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, action="append", required=True)
    parser.add_argument("--source-documents", type=Path, action="append", required=True)
    parser.add_argument("--output-manifest", type=Path, required=True)
    parser.add_argument("--output-documents", type=Path, required=True)
    args = parser.parse_args()
    if len(args.source_manifest) != len(args.source_documents):
        parser.error("Pass one --source-documents path for each --source-manifest.")
    sources = list(zip(args.source_manifest, args.source_documents))
    try:
        import json
        print(json.dumps(merge_manifests(
            args.base_manifest, args.base_documents, sources,
            args.output_manifest, args.output_documents,
        ), ensure_ascii=False, indent=2))
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"English manifest merge failed: {error}") from error


if __name__ == "__main__":
    main()
