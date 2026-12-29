"""Controlled acquisition script for the pinned FineWeb-Edu shard (Google Colab / Drive).

Run on Google Colab after mounting Google Drive at /content/drive.
Downloads into Drive (NOT the repository), uses atomic .part download, verifies
remote SHA-256 before reading Parquet, refuses to overwrite existing extracted
files without --overwrite, records actual stats + samples, and keeps rights
status as pending_local_extraction.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import shutil
import tempfile
import uuid
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, BinaryIO

LOELM_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LOELM_ROOT.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from v1.prepare_dataset_v1 import is_low_quality_document

PINNED_REPO = "HuggingFaceFW/fineweb-edu"
PINNED_REVISION = "20b2c9f0d743a587e1be1cc836d0ea084fd662d4"
PINNED_PATH = "sample/10BT/000_00000.parquet"
PINNED_URL = f"https://huggingface.co/datasets/{PINNED_REPO}/resolve/{PINNED_REVISION}/{PINNED_PATH}"
PINNED_REMOTE_SHA256 = "b1ba7b2ce4cb5ea6ef42dca40263eabb85f37700d01693a68e9b30a31d78e871"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_outside_repo(drive_dir: Path, *, allow_temp_for_tests: bool = False) -> Path:
    resolved = drive_dir.expanduser().resolve()
    if not allow_temp_for_tests and (resolved == REPO_ROOT or resolved.is_relative_to(REPO_ROOT)):
        raise ValueError(
            f"Refusing to download dataset into the repository: {resolved}. "
            "Use Google Drive (e.g. /content/drive/MyDrive/loelm_v1)."
        )
    return resolved


def download_atomic(url: str, destination: Path, expected_sha256: str = PINNED_REMOTE_SHA256) -> None:
    """Publish only verified bytes; failed attempts never occupy the cache name."""
    with tempfile.TemporaryDirectory(prefix=".download-", dir=destination.parent) as tmp:
        part = Path(tmp) / "download.part"
        urllib.request.urlretrieve(url, part)
        if sha256_file(part) != expected_sha256:
            raise RuntimeError("Remote archive SHA-256 mismatch; discarded download.")
        os.replace(part, destination)


def _records(batches, remaining):
    for batch in batches:
        if remaining is not None and batch.num_rows > remaining:
            batch = batch.slice(0, remaining)
        yield from batch.to_pylist()
        if remaining is not None:
            remaining -= batch.num_rows
            if not remaining:
                break


DATASET = "fineweb-edu-sample-10bt-shard-000"
BATCH_SIZE = 128
MANIFEST_FIELDS = ("dataset_name", "file_name", "document_id", "byte_offset", "byte_length",
                   "language_code", "rights_review_status", "content_sha256", "source_url",
                   "source_revision", "archive_url", "remote_archive_sha256", "parquet_row", "dataset_license",
                   "page_rights_review_status", "page_rights_evidence")


def extract_from_parquet(parquet_path: Path | BinaryIO, pack: Path, manifest: Path, *, archive_sha: str,
                         max_docs: int | None, pq_module: Any | None, payload_name: str | None = None) -> dict[str, Any]:
    """Write one pending manifest row per accepted page; no whole-shard table."""
    if pq_module is None:
        try:
            import pyarrow.parquet as pq_module
        except ImportError as exc:
            raise SystemExit("Install pyarrow first: pip install pyarrow") from exc

    languages: Counter[str] = Counter()
    rejected: Counter[str] = Counter()
    samples: list[str] = []
    kept = total = 0
    with pq_module.ParquetFile(parquet_path) as pf:
        names = pf.schema_arrow.names
        if "text" not in names:
            raise ValueError(f"Parquet file is missing required 'text' column. Found: {names}")
        columns = [c for c in ("text", "language", "id", "url") if c in names]
        batches = pf.iter_batches(batch_size=min(BATCH_SIZE, max_docs or BATCH_SIZE), columns=columns)
        records = _records(batches, max_docs)
        with pack.open("wb") as payload, manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            for row_number, row in enumerate(records):
                total += 1
                raw = row["text"]
                if not isinstance(raw, str) or not raw.strip():
                    rejected["empty_or_non_string_text"] += 1
                    continue
                text = raw.strip()
                lang = str(row.get("language") or "").strip() or ("unknown" if "language" in names else "missing_column")
                languages[lang] += 1
                reason = is_low_quality_document(text)
                if reason is not None:
                    rejected[reason] += 1
                    continue

                data = text.encode("utf-8")
                upstream_id = str(row.get("id") or "").strip()
                key = f"id:{upstream_id}" if upstream_id else f"{PINNED_REVISION}:{PINNED_PATH}:row:{row_number}"
                writer.writerow(dict(dataset_name=DATASET, file_name=payload_name or pack.name, document_id=f"fineweb-edu:{key}",
                                     byte_offset=payload.tell(), byte_length=len(data), language_code=lang,
                                     rights_review_status="pending_local_extraction",
                                     content_sha256=hashlib.sha256(data).hexdigest(), source_url=row.get("url") or "",
                                     source_revision=PINNED_REVISION, archive_url=PINNED_URL,
                                     remote_archive_sha256=archive_sha, parquet_row=row_number, dataset_license="ODC-By-1.0",
                                     page_rights_review_status="pending", page_rights_evidence=""))
                payload.write(data)
                kept += 1
                if len(samples) < 3:
                    samples.append(text[:300])
    return {"total_documents_read": total, "kept_documents": kept,
            "language_distribution": dict(languages), "rejected_reasons": dict(rejected),
            "representative_samples": samples, "payload_sha256": sha256_file(pack),
            "payload_bytes": pack.stat().st_size}


def acquire_shard(
    drive_dir: Path,
    *,
    max_docs: int | None = None,
    overwrite: bool = False,
    expected_sha256: str = PINNED_REMOTE_SHA256,
    allow_temp_for_tests: bool = False,
    pq_module: Any | None = None,
) -> dict[str, Any]:
    if max_docs is not None and max_docs <= 0:
        raise ValueError("--max-docs must be positive")
    resolved_dir = ensure_outside_repo(drive_dir, allow_temp_for_tests=allow_temp_for_tests)
    raw_dir = resolved_dir / "raw_payloads"
    raw_dir.mkdir(parents=True, exist_ok=True)

    parquet_path = raw_dir / "000_00000.parquet"
    is_partial = max_docs is not None
    stem = f"fineweb_edu_000_00000_sample_{max_docs}" if is_partial else "fineweb_edu_000_00000"
    pack = raw_dir / f"{stem}.utf8pack"
    manifest = raw_dir / f"{stem}_documents.csv"
    report_path = raw_dir / f"{stem}_acquisition_report.json"

    if not overwrite and any(p.exists() for p in (pack, manifest, report_path)):
        raise FileExistsError("Refusing to overwrite existing outputs. Pass --overwrite explicitly.")

    if not parquet_path.is_file():
        print(f"Downloading {PINNED_URL} -> {parquet_path}")
        download_atomic(PINNED_URL, parquet_path, expected_sha256)

    # The stable report is the commit pointer. Old reports always reference their
    # original immutable directory, even while an overwrite is in progress.
    generation = raw_dir / f"{stem}.gen-{uuid.uuid4().hex}"
    with tempfile.TemporaryDirectory(prefix=".acquire-", dir=raw_dir) as tmp:
        stage = Path(tmp) / "generation"
        stage.mkdir()
        # Verify and parse the same open cache file (no pathname reopen between the two).
        with parquet_path.open("rb") as archive:
            actual_remote_sha = hashlib.file_digest(archive, "sha256").hexdigest()
            if actual_remote_sha != expected_sha256:
                parquet_path.unlink()  # Invalid old cache; the next attempt can download again.
                raise RuntimeError(f"Remote archive SHA-256 mismatch: expected {expected_sha256}, got {actual_remote_sha}")
            archive.seek(0)
            archive_bytes = os.fstat(archive.fileno()).st_size
            stats = extract_from_parquet(archive, stage / pack.name, stage / manifest.name,
                                         archive_sha=actual_remote_sha, max_docs=max_docs, pq_module=pq_module,
                                         payload_name=str(Path(generation.name) / pack.name))
        report = {"dataset_name": DATASET, "is_partial_test": is_partial, "max_docs": max_docs,
                  "source_url": PINNED_URL, "source_revision": PINNED_REVISION,
                  "remote_archive_sha256": actual_remote_sha, "remote_archive_bytes": archive_bytes,
                  "payload_path": str(generation / pack.name), "document_manifest_path": str(generation / manifest.name),
                  "document_manifest_sha256": sha256_file(stage / manifest.name), **stats,
                  "rights_review_status": "pending_local_extraction"}
        body = json.dumps(report, indent=2) + "\n"
        (stage / report_path.name).write_text(body, encoding="utf-8")
        pointer = Path(tmp) / "current.json"
        pointer.write_text(body, encoding="utf-8")
        os.replace(stage, generation)
        try:
            os.replace(pointer, report_path)
        except OSError:
            shutil.rmtree(generation)
            raise
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drive-dir", type=Path, default=Path("/content/drive/MyDrive/loelm_v1"))
    parser.add_argument("--max-docs", type=int, default=None, help="Optional cap for a limited test run.")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow overwriting existing outputs.")
    args = parser.parse_args()
    print(json.dumps(acquire_shard(args.drive_dir, max_docs=args.max_docs, overwrite=args.overwrite), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
