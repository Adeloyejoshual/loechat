"""Download small, licence-reviewed English/French text sources for LoeLM."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

LANGUAGES = {"en", "fr"}
ALLOWED_USE = {"commercial", "permission-granted"}
ALLOWED_ENCODINGS = {"ascii", "utf-8", "utf-8-sig", "iso-8859-1", "windows-1252"}
DEFAULT_MAX_FILE_BYTES = 2 * 1024 * 1024
DEFAULT_MAX_TOTAL_BYTES = 10 * 1024 * 1024
DEFAULT_TIMEOUT = 20
REQUIRED_COLUMNS = {
    "dataset_name", "source_url", "language_code", "source_encoding", "license",
    "attribution_required", "permitted_use", "date_acquired", "file_name", "notes",
}


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        raise urllib.error.HTTPError(
            req.full_url, code, "Redirects are disabled; use the reviewed final HTTPS URL.",
            headers, fp,
        )


def validate_row(row: dict[str, str], line_number: int) -> dict[str, str]:
    missing = [column for column in REQUIRED_COLUMNS if not (row.get(column) or "").strip()]
    if missing:
        raise ValueError(f"CSV line {line_number}: missing values for {', '.join(sorted(missing))}.")
    language = row["language_code"].strip().lower()
    if language not in LANGUAGES:
        raise ValueError(f"CSV line {line_number}: language_code must be en or fr.")
    if row["permitted_use"].strip().lower() not in ALLOWED_USE:
        raise ValueError("Only commercial or explicitly permission-granted sources are accepted.")
    if not row["source_url"].strip().startswith("https://"):
        raise ValueError(f"CSV line {line_number}: source_url must use HTTPS.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.txt", row["file_name"].strip()):
        raise ValueError(f"CSV line {line_number}: file_name must be a simple .txt filename.")
    if row["source_encoding"].strip().lower() not in ALLOWED_ENCODINGS:
        raise ValueError(f"CSV line {line_number}: unsupported source_encoding.")
    return {key: value.strip() for key, value in row.items() if key is not None}


def read_manifest(manifest: Path) -> list[dict[str, str]]:
    with manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
            raise ValueError("Manifest is missing one or more required CSV columns.")
        rows = []
        for line_number, row in enumerate(reader, start=2):
            if not any((value or "").strip() for value in row.values()):
                continue
            rows.append(validate_row(row, line_number))
    if not rows:
        raise ValueError("No reviewed data sources found in the manifest.")
    names = [row["file_name"] for row in rows]
    if len(names) != len(set(names)):
        raise ValueError("Each manifest entry must have a unique file_name.")
    return rows


def download_text(url: str, max_bytes: int, source_encoding: str = "utf-8",
                  timeout: int = DEFAULT_TIMEOUT) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "LoeLM-Research-Dataset-Downloader/1.0"}
    )
    opener = urllib.request.build_opener(NoRedirectHandler)
    with opener.open(request, timeout=timeout) as response:
        content_type = response.headers.get("Content-Type", "").lower()
        if any(kind in content_type for kind in ("text/html", "application/zip", "application/gzip")):
            raise ValueError(f"Refusing non-plain-text response: {content_type}")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError(f"Downloaded file exceeds the {max_bytes}-byte limit.")
    if not raw:
        raise ValueError("Downloaded file is empty.")
    try:
        text = raw.decode(source_encoding, errors="strict")
    except (UnicodeDecodeError, LookupError) as error:
        raise ValueError(f"Downloaded file is not valid {source_encoding} text.") from error
    return text.lstrip("\ufeff").encode("utf-8")


def save_atomically(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def collect_sources(manifest: Path, output_dir: Path,
                    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
                    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
                    language: str | None = None) -> dict[str, Any]:
    if max_file_bytes < 1 or max_total_bytes < 1:
        raise ValueError("Byte limits must be positive.")
    rows = read_manifest(manifest)
    if language is not None:
        language = language.strip().lower()
        if language not in LANGUAGES:
            raise ValueError("language must be 'en' or 'fr'.")
        rows = [row for row in rows if row["language_code"].lower() == language]
        if not rows:
            raise ValueError(f"No {language} sources found in the manifest.")
    results, total = [], 0
    language_totals = {"en": 0, "fr": 0}
    for row in rows:
        data = download_text(row["source_url"], max_file_bytes, row["source_encoding"].lower())
        if total + len(data) > max_total_bytes:
            raise ValueError(f"Total download would exceed the {max_total_bytes}-byte limit.")
        language = row["language_code"].lower()
        destination = output_dir / language / row["file_name"]
        save_atomically(destination, data)
        total += len(data)
        language_totals[language] += len(data)
        results.append({
            "dataset_name": row["dataset_name"], "language_code": language,
            "license": row["license"], "file": str(destination),
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        })
    return {"files_downloaded": len(results), "total_bytes": total,
            "bytes_by_language": language_totals, "files": results}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download reviewed English/French HTTPS text sources.")
    parser.add_argument("--manifest", type=Path, default=Path("loelm/data_sources.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/raw"))
    parser.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES)
    parser.add_argument("--max-total-bytes", type=int, default=DEFAULT_MAX_TOTAL_BYTES)
    parser.add_argument("--language", choices=("en", "fr"), help="Download only one language.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        report = collect_sources(
            args.manifest, args.output_dir, args.max_file_bytes,
            args.max_total_bytes, args.language
        )
    except (OSError, ValueError, urllib.error.URLError) as error:
        raise SystemExit(f"LoeLM data download failed: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
