"""Controlled acquisition script for the pinned FineWeb-Edu shard (Google Colab / Drive).

Run on Google Colab after mounting Google Drive at /content/drive.
Downloads into Drive (NOT the repository), uses atomic .part download, verifies
remote SHA-256 before reading Parquet, refuses to overwrite existing extracted
files without --overwrite, records actual stats + samples, and keeps rights
status as pending_local_extraction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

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


def download_atomic(url: str, destination: Path) -> None:
    """Download to a .part file and atomically replace destination when complete."""
    part_path = destination.with_suffix(destination.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, part_path)
        os.replace(part_path, destination)
    except BaseException:
        if part_path.exists():
            part_path.unlink(missing_ok=True)
        raise


def extract_from_parquet(
    parquet_path: Path,
    out_txt: Path,
    *,
    max_docs: int | None = None,
    pq_module: Any | None = None,
) -> dict[str, Any]:
    """Validate Parquet schema and extract filtered UTF-8 documents."""
    if pq_module is None:
        try:
            import pyarrow.parquet as pq_module
        except ImportError as exc:
            raise SystemExit("Install pyarrow first: pip install pyarrow") from exc

    pf = pq_module.ParquetFile(parquet_path)
    col_names = set(pf.schema_arrow.names)
    if "text" not in col_names:
        raise ValueError(f"Parquet file is missing required 'text' column. Found: {sorted(col_names)}")

    has_language = "language" in col_names
    cols_to_read = ["text", "language"] if has_language else ["text"]
    table = pq_module.read_table(parquet_path, columns=cols_to_read)

    languages: Counter[str] = Counter()
    rejected: Counter[str] = Counter()
    samples: list[str] = []
    kept = 0
    total = 0

    tmp_txt = out_txt.with_suffix(out_txt.suffix + ".tmp")
    with tmp_txt.open("w", encoding="utf-8") as out:
        for row_idx in range(table.num_rows):
            if max_docs is not None and total >= max_docs:
                break
            total += 1
            raw_text = table["text"][row_idx].as_py()
            if not isinstance(raw_text, str) or not raw_text.strip():
                rejected["empty_or_non_string_text"] += 1
                continue
            text = raw_text.strip()
            if has_language:
                raw_lang = table["language"][row_idx].as_py()
                lang = str(raw_lang).strip() if raw_lang is not None and str(raw_lang).strip() else "unknown"
            else:
                lang = "missing_column"
            languages[lang] += 1

            reason = is_low_quality_document(text)
            if reason is not None:
                rejected[reason] += 1
                continue

            out.write(text + "\n\n")
            kept += 1
            if len(samples) < 3:
                samples.append(text[:300])

    os.replace(tmp_txt, out_txt)
    return {
        "total_documents_read": total,
        "kept_documents": kept,
        "language_distribution": dict(languages),
        "rejected_reasons": dict(rejected),
        "representative_samples": samples,
        "extracted_txt_sha256": sha256_file(out_txt),
        "extracted_txt_bytes": out_txt.stat().st_size,
    }


def acquire_shard(
    drive_dir: Path,
    *,
    max_docs: int | None = None,
    overwrite: bool = False,
    expected_sha256: str = PINNED_REMOTE_SHA256,
    allow_temp_for_tests: bool = False,
    pq_module: Any | None = None,
) -> dict[str, Any]:
    resolved_dir = ensure_outside_repo(drive_dir, allow_temp_for_tests=allow_temp_for_tests)
    raw_dir = resolved_dir / "raw_payloads"
    raw_dir.mkdir(parents=True, exist_ok=True)

    parquet_path = raw_dir / "000_00000.parquet"
    is_partial = max_docs is not None
    stem = f"fineweb_edu_000_00000_sample_{max_docs}" if is_partial else "fineweb_edu_000_00000"
    out_txt = raw_dir / f"{stem}.txt"
    report_path = raw_dir / f"{stem}_acquisition_report.json"

    if not overwrite and (out_txt.exists() or report_path.exists()):
        raise FileExistsError(
            f"Refusing to overwrite existing output ({out_txt} or {report_path}). Pass --overwrite explicitly."
        )

    if not parquet_path.is_file():
        print(f"Downloading {PINNED_URL} -> {parquet_path}")
        download_atomic(PINNED_URL, parquet_path)

    actual_remote_sha = sha256_file(parquet_path)
    if actual_remote_sha != expected_sha256:
        raise RuntimeError(
            f"Remote archive SHA-256 mismatch: expected {expected_sha256}, got {actual_remote_sha}"
        )

    stats = extract_from_parquet(parquet_path, out_txt, max_docs=max_docs, pq_module=pq_module)
    report: dict[str, Any] = {
        "dataset_name": "fineweb-edu-sample-10bt-shard-000",
        "is_partial_test": is_partial,
        "max_docs": max_docs,
        "source_url": PINNED_URL,
        "source_revision": PINNED_REVISION,
        "remote_archive_sha256": actual_remote_sha,
        "remote_archive_bytes": parquet_path.stat().st_size,
        "extracted_txt_path": str(out_txt),
        **stats,
        "rights_review_status": "pending_local_extraction",
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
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
