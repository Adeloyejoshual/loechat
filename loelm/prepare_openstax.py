"""Prepare only human-approved OpenStax CNXML chapters for the English corpus.

The tool fails closed on pending review rows, fetches pinned files through the
GitHub API, verifies source hashes, and keeps local text under ignored loelm/data/.
It does not make legal decisions or endorse the quality of extracted text.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import re
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Callable

try:
    from .validate_english_manifest import validate_rights_evidence
except ImportError:
    from validate_english_manifest import validate_rights_evidence

APPROVED_USES = {"commercial", "permission-granted", "public-domain"}
QUEUE_FIELDS = {
    "dataset_name", "document_id", "title", "source_category", "source_url",
    "source_revision", "source_file", "record_sha256", "language_code",
    "declared_license", "reviewed_license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
    "rights_review_notes", "acquisition_status",
}
MANIFEST_FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "file_name", "content_sha256", "language_code",
    "source_encoding", "license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
    "rights_review_notes", "split", "notes",
]
REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
DOC_ID_RE = re.compile(r"^m[0-9]+$")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_queue(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("OpenStax review queue is empty.")
        missing = sorted(QUEUE_FIELDS - set(reader.fieldnames))
        if missing:
            raise ValueError(f"Review queue missing columns: {', '.join(missing)}")
        rows = [{k: (v or "").strip() for k, v in row.items() if k}
                for row in reader if any((v or "").strip() for v in row.values())]
    if not rows:
        raise ValueError("OpenStax review queue has no rows.")
    return rows


def validate_review_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    for index, row in enumerate(rows, 2):
        where = f"queue row {index} ({row.get('document_id', '?')})"
        if row.get("rights_review_status") not in {"approved", "excluded"}:
            raise ValueError(f"{where}: rights review is pending; no source text will be fetched.")
        review_fields = ["reviewed_license", "attribution_required", "rights_reviewed_by",
                         "rights_reviewed_on", "rights_review_notes"]
        if row["rights_review_status"] == "approved":
            review_fields.append("permitted_use")
        missing = sorted(field for field in review_fields if not row.get(field))
        # These fields describe the source identity, rather than the human decision.
        decision_fields = {
            "reviewed_license", "permitted_use", "attribution_required",
            "rights_reviewed_by", "rights_reviewed_on", "rights_review_notes",
            "rights_review_status",
        }
        identity_fields = QUEUE_FIELDS - decision_fields
        missing.extend(sorted(field for field in identity_fields if not row.get(field)))
        if missing:
            raise ValueError(f"{where}: missing {', '.join(missing)}")
        if row["attribution_required"].casefold() not in {"yes", "no"}:
            raise ValueError(f"{where}: attribution_required must be yes or no after review.")
        try:
            date.fromisoformat(row["rights_reviewed_on"])
        except ValueError as error:
            raise ValueError(f"{where}: rights_reviewed_on must be YYYY-MM-DD.") from error
        if not REVISION_RE.fullmatch(row["source_revision"]):
            raise ValueError(f"{where}: source_revision must be a pinned 40-character Git commit.")
        if not DOC_ID_RE.fullmatch(row["document_id"]):
            raise ValueError(f"{where}: unsafe OpenStax document ID.")
        expected_path = f"modules/{row['document_id']}/index.cnxml"
        expected_url = (
            f"https://github.com/openstax/minibook/blob/{row['source_revision']}/{expected_path}"
        )
        if row["source_file"] != expected_url or row["source_url"] != expected_url:
            raise ValueError(f"{where}: source URLs do not match the pinned OpenStax path.")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", row["record_sha256"]):
            raise ValueError(f"{where}: invalid source-file SHA-256.")
        if row["language_code"].casefold() != "en" or row["source_category"] != "education":
            raise ValueError(f"{where}: expected an English education document.")
        if row["document_id"] in seen:
            raise ValueError(f"{where}: duplicate document ID.")
        seen.add(row["document_id"])
        if row["rights_review_status"] == "approved":
            if row["permitted_use"] not in APPROVED_USES:
                raise ValueError(f"{where}: approved row has unsupported permitted_use.")
            evidence_row = {**row, "license": row["reviewed_license"]}
            validate_rights_evidence(evidence_row, where)
    return [row for row in rows if row["rights_review_status"] == "approved"]


def fetch_github_file(source_file: str) -> bytes:
    parsed = urllib.parse.urlsplit(source_file)
    parts = parsed.path.strip("/").split("/")
    if (parsed.scheme != "https" or parsed.netloc != "github.com" or len(parts) != 7
            or parts[:2] != ["openstax", "minibook"] or parts[2] != "blob"):
        raise ValueError("Refusing a source URL outside the pinned OpenStax repository.")
    revision, *file_parts = parts[3:]
    if not REVISION_RE.fullmatch(revision) or "/".join(file_parts).count("/") != 2:
        raise ValueError("Invalid pinned GitHub source path.")
    api_path = urllib.parse.quote("/".join(file_parts), safe="/")
    api_url = (f"https://api.github.com/repos/openstax/minibook/contents/{api_path}"
               f"?ref={revision}")
    request = urllib.request.Request(api_url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "LoeLM-reviewed-source-preparer/1.0",
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("encoding") != "base64" or not isinstance(payload.get("content"), str):
        raise ValueError("GitHub API did not return a base64 file blob.")
    return base64.b64decode("".join(payload["content"].split()), validate=True)


def cnxml_to_text(raw: bytes, title: str) -> bytes:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError(f"Invalid CNXML document: {error}") from error
    content = next((node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "content"), None)
    if content is None:
        raise ValueError("CNXML document has no content element.")
    blocks: list[str] = []
    paragraph_count = 0
    for node in content.iter():
        local_name = node.tag.rsplit("}", 1)[-1]
        if local_name not in {"title", "para"}:
            continue
        value = " ".join("".join(node.itertext()).split())
        if value and (not blocks or value != blocks[-1]):
            blocks.append(value)
            paragraph_count += local_name == "para"
    if paragraph_count == 0:
        raise ValueError("CNXML extraction produced no readable paragraph content.")
    source_title = " ".join(title.split())
    if source_title and (not blocks or blocks[0] != source_title):
        blocks.insert(0, source_title)
    return ("<|document|>\n\n" + "\n\n".join(blocks) + "\n").encode("utf-8")


def prepare_openstax(queue_path: Path, output_dir: Path, manifest_path: Path,
                     fetcher: Callable[[str], bytes] = fetch_github_file) -> dict:
    rows = read_queue(queue_path)
    approved = validate_review_rows(rows)
    if not approved:
        raise ValueError("No OpenStax documents are approved for acquisition.")
    output_dir, manifest_path = output_dir.expanduser(), manifest_path.expanduser()
    if output_dir.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite an existing OpenStax output or manifest.")
    if output_dir.resolve() == manifest_path.resolve():
        raise ValueError("Output directory and manifest path must differ.")

    # Review status for every queue row was checked before the first network fetch.
    prepared: list[tuple[dict[str, str], bytes]] = []
    for row in approved:
        raw = fetcher(row["source_file"])
        if sha256_bytes(raw) != row["record_sha256"].lower():
            raise ValueError(f"{row['document_id']}: pinned source SHA-256 mismatch.")
        prepared.append((row, cnxml_to_text(raw, row["title"])))

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".openstax-", dir=output_dir.parent))
    staged_docs = stage / "documents"
    staged_docs.mkdir()
    staged_manifest = stage / "manifest.csv"
    manifest_rows = []
    try:
        for row, text in prepared:
            file_name = f"openstax-{row['document_id']}.txt"
            (staged_docs / file_name).write_bytes(text)
            manifest_rows.append({
                "dataset_name": row["dataset_name"],
                "document_id": row["document_id"],
                "source_category": row["source_category"],
                "source_url": row["source_url"],
                "source_revision": row["source_revision"],
                "file_name": file_name,
                "content_sha256": sha256_bytes(text),
                "language_code": "en",
                "source_encoding": "utf-8",
                "license": row["reviewed_license"],
                "permitted_use": row["permitted_use"],
                "attribution_required": row["attribution_required"].casefold(),
                "rights_review_status": "approved",
                "rights_reviewed_by": row["rights_reviewed_by"],
                "rights_reviewed_on": row["rights_reviewed_on"],
                "rights_review_notes": row["rights_review_notes"],
                "split": "train",
                "notes": (
                    f"Title: {row['title']}; source-file SHA-256: {row['record_sha256']}; "
                    "CNXML conversion extracts title/paragraph text; verify math/table/media "
                    "loss and preserve all required attribution."
                ),
            })
        with staged_manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(manifest_rows)
        os.replace(staged_docs, output_dir)
        try:
            os.replace(staged_manifest, manifest_path)
        except Exception:
            import shutil
            shutil.rmtree(output_dir, ignore_errors=True)
            raise
    finally:
        import shutil
        shutil.rmtree(stage, ignore_errors=True)
    return {"documents": len(prepared), "manifest": str(manifest_path),
            "documents_dir": str(output_dir),
            "note": "Only approved rows were fetched; output still needs validator and human content-quality review."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-queue", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare_openstax(args.review_queue, args.output_dir, args.manifest), indent=2))
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"OpenStax preparation failed: {error}") from error


if __name__ == "__main__":
    main()
