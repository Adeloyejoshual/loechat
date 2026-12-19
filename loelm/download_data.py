"""Download small, licence-reviewed English/French text sources for LoeLM."""
from __future__ import annotations

import argparse
import codecs
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

LANGUAGES = {"en", "fr"}
# "public-domain" added: it is commercially usable. Remove it to be stricter.
ALLOWED_USE = {"commercial", "permission-granted", "public-domain"}
# Canonical codec names, so aliases like latin-1, latin1, utf8, cp1252 all work.
ALLOWED_ENCODINGS = {"ascii", "utf-8", "utf-8-sig", "iso8859-1", "cp1252"}

DEFAULT_MAX_FILE_BYTES = 10 * 1024 * 1024
DEFAULT_MAX_TOTAL_BYTES = 50 * 1024 * 1024
DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 2
MAX_REDIRECTS = 5
RETRY_STATUS = {429, 500, 502, 503, 504}

REQUIRED_COLUMNS = {
    "dataset_name", "source_url", "language_code", "source_encoding",
    "license", "permitted_use", "file_name",
}
OPTIONAL_COLUMNS = {"attribution_required", "date_acquired", "notes"}

USER_AGENT = (
    "Mozilla/5.0 (compatible; LoeLM-Research-Dataset-Downloader/1.1; "
    "+reviewed-sources-only)"
)


class HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow a few redirects, but never downgrade away from HTTPS."""

    max_redirections = MAX_REDIRECTS

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> Any:
        if not newurl.lower().startswith("https://"):
            raise urllib.error.HTTPError(
                req.full_url, code,
                f"Redirect to non-HTTPS URL refused: {newurl}", headers, fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def canonical_encoding(name: str) -> str:
    try:
        return codecs.lookup(name.strip()).name
    except LookupError:
        return ""


def validate_row(row: dict[str, str], line_number: int) -> dict[str, str]:
    row = {k: (v or "").strip() for k, v in row.items() if k is not None}
    where = f"CSV line {line_number}"

    missing = sorted(c for c in REQUIRED_COLUMNS if not row.get(c))
    if missing:
        raise ValueError(f"{where}: missing values for {', '.join(missing)}.")

    language = row["language_code"].lower()
    if language not in LANGUAGES:
        raise ValueError(f"{where}: language_code must be 'en' or 'fr', got '{row['language_code']}'.")
    row["language_code"] = language

    use = row["permitted_use"].lower()
    if use not in ALLOWED_USE:
        raise ValueError(
            f"{where}: permitted_use '{row['permitted_use']}' not accepted "
            f"(allowed: {', '.join(sorted(ALLOWED_USE))})."
        )
    row["permitted_use"] = use

    if not row["source_url"].lower().startswith("https://"):
        raise ValueError(f"{where}: source_url must use HTTPS.")

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.txt", row["file_name"]):
        raise ValueError(f"{where}: file_name must be a simple .txt filename.")

    encoding = canonical_encoding(row["source_encoding"])
    if encoding not in ALLOWED_ENCODINGS:
        raise ValueError(
            f"{where}: unsupported source_encoding '{row['source_encoding']}' "
            "(use utf-8, utf-8-sig, ascii, iso-8859-1/latin-1 or windows-1252)."
        )
    row["source_encoding"] = encoding
    return row


def read_manifest(manifest: Path) -> list[dict[str, str]]:
    if not manifest.is_file():
        raise ValueError(
            f"Manifest not found: {manifest.resolve()} "
            "(use --manifest, and check your working directory)."
        )
    text = manifest.read_text(encoding="utf-8-sig")
    header_line = text.splitlines()[0] if text.strip() else ""
    delimiter = max(",;\t", key=header_line.count)  # handles French-Excel ';' CSVs

    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("Manifest is empty.")
    reader.fieldnames = [(n or "").strip().lower() for n in reader.fieldnames]
    absent = REQUIRED_COLUMNS - set(reader.fieldnames)
    if absent:
        raise ValueError(
            f"Manifest is missing required columns: {', '.join(sorted(absent))}. "
            f"Found: {', '.join(reader.fieldnames)}."
        )

    rows = []
    for line_number, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values() if not isinstance(v, list)):
            continue
        rows.append(validate_row(row, line_number))
    if not rows:
        raise ValueError("No reviewed data sources found in the manifest.")

    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row["language_code"], row["file_name"])
        if key in seen:
            raise ValueError(f"Duplicate file_name '{row['file_name']}' for language {row['language_code']}.")
        seen.add(key)
    return rows


def _fetch_once(url: str, max_bytes: int, timeout: int) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain, */*;q=0.5"}
    )
    opener = urllib.request.build_opener(HttpsOnlyRedirectHandler)
    with opener.open(request, timeout=timeout) as response:
        if not response.geturl().lower().startswith("https://"):
            raise ValueError("Final URL is not HTTPS.")
        content_type = response.headers.get("Content-Type", "").lower()
        if any(k in content_type for k in ("text/html", "application/zip", "application/gzip", "application/pdf")):
            raise ValueError(f"Refusing non-plain-text response: {content_type}")
        declared = response.headers.get("Content-Length")
        if declared and declared.isdigit() and int(declared) > max_bytes:
            raise ValueError(f"Server reports {declared} bytes, over the {max_bytes}-byte limit.")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError(f"Downloaded file exceeds the {max_bytes}-byte limit.")
    return raw


def download_text(url: str, max_bytes: int, source_encoding: str = "utf-8",
                  timeout: int = DEFAULT_TIMEOUT, retries: int = DEFAULT_RETRIES) -> bytes:
    raw = b""
    for attempt in range(retries + 1):
        try:
            raw = _fetch_once(url, max_bytes, timeout)
            break
        except urllib.error.HTTPError as error:
            if error.code in RETRY_STATUS and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise

    if not raw:
        raise ValueError("Downloaded file is empty.")
    head = raw[:512].lstrip().lower()
    if head.startswith((b"<!doctype html", b"<html", b"<?xml")):
        raise ValueError("Response looks like HTML/XML, not plain text.")
    if raw[:2] == b"PK" or raw[:2] == b"\x1f\x8b":
        raise ValueError("Response looks like a zip/gzip archive, not plain text.")
    try:
        text = raw.decode(source_encoding, errors="strict")
    except (UnicodeDecodeError, LookupError) as error:
        raise ValueError(
            f"Downloaded file is not valid {source_encoding} text "
            "(fix source_encoding in the manifest)."
        ) from error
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
        temporary = None
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def collect_sources(manifest: Path, output_dir: Path,
                    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
                    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
                    language: str | None = None,
                    timeout: int = DEFAULT_TIMEOUT,
                    retries: int = DEFAULT_RETRIES) -> dict[str, Any]:
    if max_file_bytes < 1 or max_total_bytes < 1:
        raise ValueError("Byte limits must be positive.")
    rows = read_manifest(manifest)
    if language is not None:
        language_filter = language.strip().lower()
        if language_filter not in LANGUAGES:
            raise ValueError("language must be 'en' or 'fr'.")
        rows = [r for r in rows if r["language_code"] == language_filter]
        if not rows:
            raise ValueError(f"No {language_filter} sources found in the manifest.")

    results: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    total = 0
    language_totals = {"en": 0, "fr": 0}

    for row in rows:
        name = row["file_name"]
        try:
            data = download_text(
                row["source_url"], max_file_bytes, row["source_encoding"], timeout, retries
            )
            expected_sha256 = row.get("content_sha256", "").strip().lower()
            actual_sha256 = hashlib.sha256(data).hexdigest()
            if expected_sha256 and actual_sha256 != expected_sha256:
                raise ValueError(
                    f"SHA-256 mismatch for {name}: expected {expected_sha256}, got {actual_sha256}."
                )
            if total + len(data) > max_total_bytes:
                raise ValueError(f"Would exceed the {max_total_bytes}-byte total limit.")
            row_language = row["language_code"]
            destination = output_dir / row_language / name
            save_atomically(destination, data)
        except (OSError, ValueError, urllib.error.URLError) as error:
            failures.append({"file_name": name, "url": row["source_url"], "error": str(error)})
            continue
        total += len(data)
        language_totals[row_language] += len(data)
        results.append({
            "dataset_name": row["dataset_name"], "language_code": row_language,
            "license": row["license"], "file": str(destination),
            "bytes": len(data), "sha256": actual_sha256,
        })

    return {
        "files_downloaded": len(results), "files_failed": len(failures),
        "total_bytes": total, "bytes_by_language": language_totals,
        "files": results, "failures": failures,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download reviewed English/French HTTPS text sources.")
    parser.add_argument("--manifest", type=Path, default=Path("loelm/data_sources.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/raw"))
    parser.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES)
    parser.add_argument("--max-total-bytes", type=int, default=DEFAULT_MAX_TOTAL_BYTES)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--language", choices=("en", "fr"), help="Download only one language.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        report = collect_sources(
            args.manifest, args.output_dir, args.max_file_bytes,
            args.max_total_bytes, args.language, args.timeout, args.retries,
        )
    except (OSError, ValueError, urllib.error.URLError) as error:
        raise SystemExit(f"LoeLM data download failed: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["files_failed"]:
        print(f"{report['files_failed']} source(s) failed; see 'failures' above.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
