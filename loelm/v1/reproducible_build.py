"""Pinned-manifest creation and independent rebuild verification for LoeLM V1.

Subcommands:

- ``pin``: build the canonical pinned source manifest from the human
  permission register and the payload files. Only register entries whose
  human verification status is already ``approved`` are included; pending or
  rejected entries are listed as skipped, never auto-approved. Payload bytes
  must hash to the registered ``content_sha256`` or pinning refuses.
- ``canonicalize``: rewrite an existing reviewed manifest CSV (for example a
  per-page FineWeb review copy) into canonical bytes: same header/columns,
  rows sorted by ``(document_id, content_sha256)``, ``\\n`` line endings.
  Canonical bytes make the manifest pin independent of acquisition row order.
- ``verify``: independently check one prepared output directory (report
  schema/policy, split bytes and hashes, document counts, document-ID sets,
  document-level disjointness across splits, and normalized-paragraph
  disjointness across splits). Absolute paths recorded in the report are
  ignored; files are located beside ``dataset_report.json``.
- ``compare``: verify two independent rebuild outputs and compare manifest
  bytes, permission-register bytes, per-split hashes/counts, and exact
  document-ID sets. Writes a portable rebuild report (no absolute paths).

Canonical manifest bytes are defined as UTF-8 CSV with the fixed field order
below, ``QUOTE_MINIMAL`` quoting, ``\\n`` line terminators, and rows sorted by
``document_id`` (then ``content_sha256``). Re-running ``pin`` or
``canonicalize`` on unchanged inputs must reproduce identical bytes.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import platform
import re
import sys
from pathlib import Path
from typing import Any

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from v1.config import PROTECTED_CHECKPOINTS, PROTECTED_CHECKPOINT_SHA256, is_excluded_source
from v1.permission_register import load_permission_register
from v1.prepare_dataset_v1 import document_ids_digest, normalize_for_hash, sha256_text
from v1.prepared_inputs import POLICY, REPORT_SCHEMA

PINNED_MANIFEST_FIELDS: tuple[str, ...] = (
    "dataset_name",
    "file_name",
    "document_id",
    "source_url",
    "source_revision",
    "language_code",
    "rights_review_status",
    "content_sha256",
    "dataset_license",
    "notes",
)

_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
SPLIT_NAMES = ("train", "validation", "test")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_csv_bytes(fieldnames, rows) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer,
        fieldnames=list(fieldnames),
        lineterminator="\n",
        quoting=csv.QUOTE_MINIMAL,
        extrasaction="ignore",
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row.get(key, "") for key in fieldnames})
    return buffer.getvalue().encode("utf-8")


def canonicalize_manifest_bytes(raw: bytes) -> bytes:
    """Return canonical bytes for an existing reviewed manifest CSV."""
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise ValueError("Manifest CSV is empty.")
    rows = [
        {key: (value or "") for key, value in row.items() if key}
        for row in reader
        if any((value or "").strip() for value in row.values())
    ]
    rows.sort(key=lambda r: ((r.get("document_id") or r.get("file_name") or ""), r.get("content_sha256") or ""))
    return _canonical_csv_bytes(reader.fieldnames, rows)


def _read_payload(payload_dir: Path, file_name: str, document_id: str) -> bytes:
    payload_path = (payload_dir / file_name)
    if not payload_path.resolve().is_relative_to(payload_dir.resolve()):
        raise ValueError(f"{document_id}: payload file_name escapes the payload directory: {file_name!r}")
    if not payload_path.is_file():
        raise FileNotFoundError(f"{document_id}: registered payload not found: {payload_path}")
    return payload_path.read_bytes()


def create_pinned_manifest(
    *,
    register_path: Path,
    payload_dir: Path,
    expected_register_sha256: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Build canonical pinned-manifest bytes from approved register entries only.

    Returns ``(manifest_bytes, pin_record)``. Pending/rejected entries are
    reported in ``pin_record["skipped"]`` and never included. Excluded sources
    and payload hash mismatches are hard errors, not skips.
    """
    register = load_permission_register(register_path, expected_register_sha256)
    rows: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    for entry in sorted(register.entries.values(), key=lambda e: e.document_id):
        if not entry.approved:
            skipped.append({
                "document_id": entry.document_id,
                "reason": f"human_verification_status:{entry.human_verification_status}",
            })
            continue
        excluded = is_excluded_source(f"{entry.dataset_name} {entry.file_name} {entry.source_url}")
        if excluded is not None:
            raise ValueError(
                f"{entry.document_id}: register entry names an excluded source ({excluded}); refusing to pin."
            )
        raw = _read_payload(payload_dir, entry.file_name, entry.document_id)
        actual = _sha256_bytes(raw)
        if actual != entry.content_sha256:
            raise ValueError(
                f"{entry.document_id}: payload SHA-256 {actual} does not match the "
                f"registered content_sha256 {entry.content_sha256}; refusing to pin corrupt/mismatched bytes."
            )
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"{entry.document_id}: payload is not valid UTF-8; refusing to pin.") from exc
        rows.append({
            "dataset_name": entry.dataset_name,
            "file_name": entry.file_name,
            "document_id": entry.document_id,
            "source_url": entry.source_url,
            "source_revision": entry.source_revision,
            "language_code": "en",
            "rights_review_status": "approved",
            "content_sha256": entry.content_sha256,
            "dataset_license": entry.licence_basis,
            "notes": f"review_ref={entry.review_ref}; evidence={entry.evidence_location}",
        })
    manifest_bytes = _canonical_csv_bytes(PINNED_MANIFEST_FIELDS, rows)
    pin_record: dict[str, Any] = {
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "permission_register_sha256": register.sha256,
        "documents": len(rows),
        "document_ids": [row["document_id"] for row in rows],
        "skipped_unapproved": skipped,
    }
    return manifest_bytes, pin_record


def _paragraphs(data: bytes) -> list[str]:
    if not data:
        return []
    text = data.decode("utf-8")
    if text.endswith("\n"):
        text = text[:-1]
    return [block for block in text.split("\n\n")] if text else []


def verify_prepared_output(output_dir: Path, *, require_splits: tuple[str, ...] = ("train", "validation")) -> dict[str, Any]:
    """Independently verify one prepared output. Raises ValueError on any mismatch."""
    report_path = Path(output_dir) / "dataset_report.json"
    if not report_path.is_file():
        raise FileNotFoundError(f"Missing prepared report: {report_path}")
    try:
        report = json.loads(report_path.read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Prepared report is not valid JSON.") from exc
    if not isinstance(report, dict):
        raise ValueError("Prepared report is not a JSON object.")
    if report.get("schema_version") != REPORT_SCHEMA or report.get("rights_policy") != POLICY \
            or report.get("pipeline") != "LoeLM-V1-dataset":
        raise ValueError("Not a current permission-register V1 preparation report. Re-run dataset preparation.")
    for key in ("manifest_sha256", "permission_register_sha256"):
        value = report.get(key)
        if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
            raise ValueError(f"Report {key} must be a 64-hex digest.")
    if report.get("leakage_check") != "passed":
        raise ValueError("Report leakage_check is not 'passed'.")
    splits = report.get("splits")
    if not isinstance(splits, dict) or set(splits) != set(SPLIT_NAMES):
        raise ValueError("Report must describe exactly train, validation, and test splits.")

    seen_ids: dict[str, str] = {}
    seen_paragraphs: dict[str, str] = {}
    verified_splits: dict[str, Any] = {}
    for split_name in SPLIT_NAMES:
        stat = splits[split_name]
        if not isinstance(stat, dict):
            raise ValueError(f"Report split {split_name} is malformed.")
        split_path = Path(output_dir) / f"{split_name}.txt"
        if not split_path.is_file():
            raise ValueError(f"Missing prepared split file: {split_path}")
        data = split_path.read_bytes()
        if stat.get("bytes") != len(data) or stat.get("sha256") != _sha256_bytes(data):
            raise ValueError(f"Split {split_name} bytes do not match the preparation report (corruption or tampering).")
        blocks = _paragraphs(data)
        if len(blocks) != stat.get("documents"):
            raise ValueError(f"Split {split_name} document count does not match the report.")
        document_ids = stat.get("document_ids")
        if not isinstance(document_ids, list) or document_ids != sorted(document_ids) \
                or len(set(document_ids)) != len(document_ids):
            raise ValueError(f"Split {split_name} document_ids must be a sorted unique list.")
        if stat.get("source_documents") != len(document_ids):
            raise ValueError(f"Split {split_name} source_documents does not match document_ids.")
        if stat.get("document_ids_sha256") != document_ids_digest(document_ids):
            raise ValueError(f"Split {split_name} document_ids_sha256 does not match its document_ids.")
        if split_name in require_splits and not blocks:
            raise ValueError(f"Required split {split_name} is empty.")
        for doc_id in document_ids:
            if doc_id in seen_ids:
                raise ValueError(
                    f"Document-level split leakage: {doc_id!r} appears in both "
                    f"{seen_ids[doc_id]} and {split_name} splits."
                )
            seen_ids[doc_id] = split_name
        for block in blocks:
            digest = sha256_text(normalize_for_hash(block))
            if digest in seen_paragraphs and seen_paragraphs[digest] != split_name:
                raise ValueError(
                    f"Content split leakage: identical normalized paragraph in "
                    f"{seen_paragraphs[digest]} and {split_name} splits."
                )
            seen_paragraphs[digest] = split_name
        verified_splits[split_name] = {
            "bytes": len(data),
            "sha256": _sha256_bytes(data),
            "documents": len(blocks),
            "source_documents": len(document_ids),
            "document_ids": document_ids,
            "document_ids_sha256": document_ids_digest(document_ids),
        }
    return {
        "manifest_sha256": report["manifest_sha256"],
        "permission_register_sha256": report["permission_register_sha256"],
        "seed": report.get("seed"),
        "splits": verified_splits,
    }


def _compare_fields(label: str, left: Any, right: Any, mismatches: list[str]) -> None:
    if left != right:
        mismatches.append(f"{label}: mismatch")


def compare_prepared_outputs(rebuild_a: Path, rebuild_b: Path) -> dict[str, Any]:
    """Verify both rebuilds and compare every reproducibility-relevant field."""
    mismatches: list[str] = []
    verified: dict[str, Any] = {}
    for label, directory in (("rebuild_a", rebuild_a), ("rebuild_b", rebuild_b)):
        try:
            verified[label] = verify_prepared_output(Path(directory))
        except (FileNotFoundError, ValueError) as exc:
            mismatches.append(f"{label}: {exc}")
    report: dict[str, Any] = {
        "schema_version": 1,
        "verdict": "mismatch",
        "manifest_sha256": None,
        "permission_register_sha256": None,
        "seed": None,
        "splits": {},
        "mismatches": mismatches,
    }
    if len(verified) != 2:
        return report
    a, b = verified["rebuild_a"], verified["rebuild_b"]
    _compare_fields("manifest_sha256", a["manifest_sha256"], b["manifest_sha256"], mismatches)
    _compare_fields("permission_register_sha256", a["permission_register_sha256"], b["permission_register_sha256"], mismatches)
    _compare_fields("seed", a["seed"], b["seed"], mismatches)
    for split_name in SPLIT_NAMES:
        for field in ("bytes", "sha256", "documents", "source_documents", "document_ids", "document_ids_sha256"):
            _compare_fields(f"splits.{split_name}.{field}", a["splits"][split_name][field], b["splits"][split_name][field], mismatches)
    report.update({
        "verdict": "match" if not mismatches else "mismatch",
        "manifest_sha256": a["manifest_sha256"],
        "permission_register_sha256": a["permission_register_sha256"],
        "seed": a["seed"],
        "splits": a["splits"],
        "mismatches": mismatches,
    })
    return report


def protected_checkpoint_status() -> dict[str, Any]:
    """Hash the protected legacy checkpoints and compare with recorded digests."""
    status: dict[str, Any] = {}
    for path in PROTECTED_CHECKPOINTS:
        name = path.name
        expected = PROTECTED_CHECKPOINT_SHA256.get(name)
        if not path.is_file():
            status[name] = {"present": False, "expected_sha256": expected, "sha256": None, "ok": False}
            continue
        actual = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                actual.update(chunk)
        digest = actual.hexdigest()
        status[name] = {
            "present": True,
            "expected_sha256": expected,
            "sha256": digest,
            "ok": expected is not None and digest == expected,
        }
    return status


def _code_sha256() -> dict[str, str]:
    result = {}
    here = Path(__file__).resolve().parent
    for name in ("prepare_dataset_v1.py", "permission_register.py", "reproducible_build.py", "prepared_inputs.py", "config.py"):
        path = here / name
        result[f"loelm/v1/{name}"] = _sha256_bytes(path.read_bytes()) if path.is_file() else None
    return result


def _report_bytes(report: dict[str, Any]) -> bytes:
    return (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    pin_p = sub.add_parser("pin", help="Create the canonical pinned manifest from the permission register.")
    pin_p.add_argument("--register", type=Path, required=True)
    pin_p.add_argument("--payload-dir", type=Path, required=True)
    pin_p.add_argument("--output", type=Path, required=True)
    pin_p.add_argument("--pin-output", type=Path, default=None, help="Optional JSON pin record to write.")
    pin_p.add_argument("--expected-register-sha256", default=None)

    can_p = sub.add_parser("canonicalize", help="Rewrite a reviewed manifest CSV in canonical bytes.")
    can_p.add_argument("--input", type=Path, required=True)
    can_p.add_argument("--output", type=Path, required=True)

    ver_p = sub.add_parser("verify", help="Independently verify one prepared output directory.")
    ver_p.add_argument("--prepared-dir", type=Path, required=True)

    cmp_p = sub.add_parser("compare", help="Compare two independent rebuild outputs.")
    cmp_p.add_argument("--rebuild-a", type=Path, required=True)
    cmp_p.add_argument("--rebuild-b", type=Path, required=True)
    cmp_p.add_argument("--output", type=Path, required=True)
    cmp_p.add_argument("--check-protected-checkpoints", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "pin":
            manifest_bytes, pin_record = create_pinned_manifest(
                register_path=args.register,
                payload_dir=args.payload_dir,
                expected_register_sha256=args.expected_register_sha256,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(manifest_bytes)
            if args.pin_output is not None:
                args.pin_output.write_bytes(_report_bytes(pin_record))
            print(f"Pinned manifest SHA-256: {pin_record['manifest_sha256']}")
            print(f"Documents pinned: {pin_record['documents']}; skipped unapproved: {len(pin_record['skipped_unapproved'])}")
            return 0
        if args.command == "canonicalize":
            raw = args.input.read_bytes()
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(canonicalize_manifest_bytes(raw))
            print(f"Canonical manifest SHA-256: {_sha256_bytes(args.output.read_bytes())}")
            return 0
        if args.command == "verify":
            verified = verify_prepared_output(args.prepared_dir)
            print(json.dumps(verified, indent=2, sort_keys=True))
            print("Verification: passed")
            return 0
        if args.command == "compare":
            report = compare_prepared_outputs(args.rebuild_a, args.rebuild_b)
            report["environment"] = {
                "python_version": platform.python_version(),
                "platform": platform.platform(),
            }
            report["code_sha256"] = _code_sha256()
            if args.check_protected_checkpoints:
                checkpoints = protected_checkpoint_status()
                report["protected_checkpoints"] = checkpoints
                if not all(entry["ok"] for entry in checkpoints.values()):
                    report["verdict"] = "mismatch"
                    report["mismatches"] = list(report["mismatches"]) + ["protected checkpoint SHA-256 mismatch"]
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(_report_bytes(report))
            print(f"Rebuild verdict: {report['verdict']}")
            for mismatch in report["mismatches"]:
                print(f"mismatch: {mismatch}", file=sys.stderr)
            return 0 if report["verdict"] == "match" else 1
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
