"""Permission register for LoeLM V1 dataset acquisition.

The register is the human-owned record that binds one exact document version
(``document_id`` + ``content_sha256``) to its source identity, licence or
permission basis, evidence location, and human verification status.

Design rules enforced here:

- A row is approved only when ``human_verification_status == "approved"`` was
  recorded by a named human reviewer on a specific date. Nothing in this
  module derives approval from a licence label, dataset metadata, file name,
  or any other field; a CC0/public-domain/Apache label with status
  ``pending`` stays pending.
- Approval requires an evidence location (an ``https://`` URL or a
  repository-relative path) and a licence/permission basis free of unresolved
  language ("pending", "unverified", "subject to verification", ...).
- One ``document_id`` maps to exactly one exact version (one SHA-256) and
  one ``review_ref``. Reusing an ID for different bytes is a register error,
  so a document cannot silently change version between splits.
- The loader only reads and validates. It never writes, approves, or repairs
  entries. Creating/approving entries is a separate human action (editing
  the register CSV and passing review), after which the register file bytes
  are pinned by SHA-256 like the manifest.

This loader is stdlib-only so the permission check can run in a clean
environment without training dependencies.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

REGISTER_FIELDS: tuple[str, ...] = (
    "review_ref",
    "dataset_name",
    "source_url",
    "source_revision",
    "file_name",
    "document_id",
    "content_sha256",
    "licence_basis",
    "evidence_location",
    "human_verification_status",
    "reviewed_by",
    "reviewed_on",
)

VERIFY_STATUSES = frozenset({"approved", "pending", "rejected"})

_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
_REVIEW_REF_RE = re.compile(r"review:[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
_UNRESOLVED_RE = re.compile(
    r"\b(?:pending|unverified|not\s+(?:independently\s+)?verified|not\s+confirmed|"
    r"not\s+cleared|not\s+final|conditional|subject\s+to|must\s+be\s+verified|"
    r"incomplete|unresolved|unknown|tbd)\b",
    re.IGNORECASE,
)
_UNIDENTIFIED_REVIEWERS = (
    "unknown", "anonymous", "not provided", "human reviewer", "tbd", "n/a", "none",
)


@dataclass(frozen=True)
class PermissionEntry:
    """One exact document version and its human permission record."""

    review_ref: str
    dataset_name: str
    source_url: str
    source_revision: str
    file_name: str
    document_id: str
    content_sha256: str
    licence_basis: str
    evidence_location: str
    human_verification_status: str
    reviewed_by: str
    reviewed_on: str

    @property
    def approved(self) -> bool:
        return self.human_verification_status == "approved"


@dataclass(frozen=True)
class PermissionRegister:
    """Validated register entries plus the SHA-256 of the exact file bytes."""

    sha256: str
    entries: dict[tuple[str, str], PermissionEntry]  # (document_id, content_sha256) -> entry
    by_review_ref: dict[str, PermissionEntry]

    def entry_for(self, document_id: str, content_sha256: str) -> PermissionEntry | None:
        return self.entries.get((document_id, content_sha256.strip().lower()))

    def __len__(self) -> int:
        return len(self.entries)


def _valid_evidence_location(value: str) -> bool:
    if not value or _UNRESOLVED_RE.search(value):
        return False
    if value.startswith(("https://", "http://")):
        return bool(urlsplit(value).hostname)
    # Repository-relative evidence path, e.g. loelm/v1/pinned_dataset/PERMISSION_BASIS.md
    if value.startswith(("/", "\\")) or ":" in value.split("/", 1)[0]:
        return False
    parts = value.split("/")
    return ".." not in parts and bool(re.fullmatch(r"[A-Za-z0-9._/-]+", value))


def _valid_relative_file_name(value: str) -> bool:
    if not value or value.startswith(("/", "\\")):
        return False
    return ".." not in value.split("/") and "\x00" not in value


def parse_permission_register(raw: bytes) -> PermissionRegister:
    """Validate register CSV bytes and return its entries. Raises ValueError.

    Validation is structural only: it cannot establish that a stated permission
    is legally sufficient or that evidence exists at the stated location.
    That judgement remains the named human reviewer's responsibility.
    """
    sha = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Permission register is not valid UTF-8.") from exc
    # Parse with csv.reader (not DictReader): callers/tests may monkeypatch
    # csv.DictReader to simulate manifest-row mutation, and the register must
    # be read from its own pinned bytes regardless.
    parsed_rows = list(csv.reader(io.StringIO(text, newline="")))
    if not parsed_rows or not any(cell.strip() for cell in parsed_rows[0]):
        raise ValueError("Permission register is empty.")
    header = [cell.strip() for cell in parsed_rows[0]]
    absent = [field for field in REGISTER_FIELDS if field not in header]
    if absent:
        raise ValueError(f"Permission register is missing columns: {', '.join(absent)}")
    column_index = {name: index for index, name in enumerate(header)}

    entries: dict[tuple[str, str], PermissionEntry] = {}
    by_ref: dict[str, PermissionEntry] = {}
    seen_documents: dict[str, str] = {}
    for line, values in enumerate(parsed_rows[1:], start=2):
        row = {
            name: (values[index].strip() if index < len(values) else "")
            for name, index in column_index.items()
        }
        if not any(row.values()):
            continue
        where = f"permission register row {line}"
        for field in ("review_ref", "dataset_name", "source_url", "source_revision",
                      "file_name", "document_id", "content_sha256", "licence_basis",
                      "human_verification_status"):
            if not row.get(field):
                raise ValueError(f"{where}: missing {field}.")
        if not _REVIEW_REF_RE.fullmatch(row["review_ref"]):
            raise ValueError(f"{where}: review_ref must look like review:<register>/<entry>.")
        if row["review_ref"] in by_ref:
            raise ValueError(f"{where}: duplicate review_ref {row['review_ref']!r}.")
        document_id = row["document_id"]
        if any(ch.isspace() for ch in document_id):
            raise ValueError(f"{where}: document_id must not contain whitespace.")
        content_sha = row["content_sha256"].lower()
        if not _SHA256_RE.fullmatch(content_sha):
            raise ValueError(f"{where}: content_sha256 must be 64 hex characters.")
        if document_id in seen_documents and seen_documents[document_id] != content_sha:
            raise ValueError(
                f"{where}: document_id {document_id!r} is already registered for "
                "different content; a document ID names one exact version."
            )
        key = (document_id, content_sha)
        if key in entries:
            raise ValueError(f"{where}: duplicate entry for {document_id!r}.")
        if not _valid_relative_file_name(row["file_name"]):
            raise ValueError(f"{where}: file_name must be a relative path inside the payload directory.")
        try:
            url = urlsplit(row["source_url"])
        except ValueError as exc:
            raise ValueError(f"{where}: source_url is not a valid URL.") from exc
        if url.scheme not in ("http", "https") or not url.hostname:
            raise ValueError(f"{where}: source_url must be an http(s) URL.")

        status = row["human_verification_status"].lower()
        if status not in VERIFY_STATUSES:
            raise ValueError(
                f"{where}: human_verification_status must be one of "
                f"{sorted(VERIFY_STATUSES)}; got {row['human_verification_status']!r}. "
                "Status is recorded by a human reviewer, never derived from a licence label."
            )
        reviewed_on = row.get("reviewed_on", "")
        if status == "approved":
            reviewer = row.get("reviewed_by", "")
            lowered = reviewer.casefold()
            if (len(reviewer) < 3 or lowered in _UNIDENTIFIED_REVIEWERS
                    or any(marker in lowered for marker in _UNIDENTIFIED_REVIEWERS[:4])):
                raise ValueError(f"{where}: approved entries need an individually identifiable reviewed_by.")
            if not reviewed_on:
                raise ValueError(f"{where}: approved entries need reviewed_on (YYYY-MM-DD).")
            if _UNRESOLVED_RE.search(row["licence_basis"]):
                raise ValueError(f"{where}: licence_basis contains unresolved rights language.")
            if not _valid_evidence_location(row.get("evidence_location", "")):
                raise ValueError(
                    f"{where}: approved entries need an evidence_location "
                    "(https URL or repository-relative path) without unresolved language."
                )
        if reviewed_on:
            try:
                parsed = date.fromisoformat(reviewed_on)
            except ValueError as exc:
                raise ValueError(f"{where}: reviewed_on must be YYYY-MM-DD.") from exc
            if parsed > date.today():
                raise ValueError(f"{where}: reviewed_on cannot be in the future.")

        entry = PermissionEntry(
            review_ref=row["review_ref"],
            dataset_name=row["dataset_name"],
            source_url=row["source_url"],
            source_revision=row["source_revision"],
            file_name=row["file_name"],
            document_id=document_id,
            content_sha256=content_sha,
            licence_basis=row["licence_basis"],
            evidence_location=row.get("evidence_location", ""),
            human_verification_status=status,
            reviewed_by=row.get("reviewed_by", ""),
            reviewed_on=reviewed_on,
        )
        entries[key] = entry
        by_ref[entry.review_ref] = entry
        seen_documents[document_id] = content_sha
    return PermissionRegister(sha256=sha, entries=entries, by_review_ref=by_ref)


def load_permission_register(path: Path, expected_sha256: str | None = None) -> PermissionRegister:
    """Read the register bytes once, optionally verify an independent pin, then parse them."""
    if not path.is_file():
        raise FileNotFoundError(f"Permission register not found: {path}")
    raw = path.read_bytes()
    register = parse_permission_register(raw)
    if expected_sha256 is not None and register.sha256 != expected_sha256.strip().lower():
        raise ValueError("Permission register SHA-256 mismatch.")
    return register
