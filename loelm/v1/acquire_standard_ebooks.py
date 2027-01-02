"""Generic pinned Standard Ebooks acquisition (parameterized).

Same evidence discipline as `acquire_pride_and_prejudice.py`, without
hard-coding one work: the caller supplies the exact repository, commit,
archive SHA-256, and licence-file SHA-256 (all verified fail-closed), plus
the human licence-basis text and evidence location to record. The archive
is the codeload zip of the pinned commit; upstream evidence files
(`LICENSE.md` required, `production-notes.md`/`colophon.xhtml` when
present) are retained byte-for-byte. Chapter payloads use the identical
deterministic extraction rule as the Pride and Prejudice acquisition
(`<p>` text, entities decoded, whitespace collapsed, blank-line joined,
UTF-8; headings/front-matter are not payloads).

Register entries are written `pending` unless a human reviewer and date
are supplied explicitly. Approval is never derived from a licence label.

Example (Huckleberry Finn corpus expansion):

    python loelm/v1/acquire_standard_ebooks.py \
      --repo standardebooks/mark-twain_the-adventures-of-huckleberry-finn \
      --commit bc5d473a5c0b7191279372c6ea87ed1a4501389c \
      --archive-sha256 7f070b76... \
      --license-sha256 d43a48ec... \
      --dataset-name standardebooks-huckleberry-finn \
      --document-prefix standardebooks:huckleberry-finn \
      --evidence-location loelm/v1/acquired_dataset/huckleberry-finn/evidence/LICENSE.md \
      --licence-basis "Mark Twain (d. 1910), ..." \
      --output-dir loelm/v1/acquired_dataset/huckleberry-finn \
      --reviewer "Adeloye Joshua Damilare" --review-date 2027-01-01

No training is performed. See the output directory's LICENCE_REVIEW.md
for the human permitted-use review that must accompany approval.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import re
import sys
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_V1_DIR = Path(__file__).resolve().parent


def _load_sibling_extractor():
    """Load extract_paragraphs from the sibling script by file path.

    Importing the `v1` package would pull in torch via config; this script
    stays stdlib-only like acquire_pride_and_prejudice.py.
    """
    path = _V1_DIR / "acquire_pride_and_prejudice.py"
    spec = importlib.util.spec_from_file_location("acquire_pride_and_prejudice_sibling", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load sibling extractor from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve via sys.modules[cls.__module__]
    spec.loader.exec_module(module)
    return module.extract_paragraphs


extract_paragraphs = _load_sibling_extractor()

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CHAPTER_RE = re.compile(r"(?:^|/)chapter-(\d+)\.xhtml$")
_OPTIONAL_EVIDENCE = ("production-notes.md", "src/epub/text/colophon.xhtml")
_REGISTER_FIELDS = (
    "review_ref", "dataset_name", "source_url", "source_revision", "file_name",
    "document_id", "content_sha256", "licence_basis", "evidence_location",
    "human_verification_status", "reviewed_by", "reviewed_on",
)


@dataclass(frozen=True)
class WorkSpec:
    repo: str
    commit: str
    archive_sha256: str
    license_sha256: str
    dataset_name: str
    document_prefix: str
    evidence_location: str
    licence_basis: str

    def validate(self) -> None:
        if not _COMMIT_RE.match(self.commit):
            raise ValueError(f"commit must be a full 40-hex SHA: {self.commit!r}")
        for label, value in (("archive_sha256", self.archive_sha256), ("license_sha256", self.license_sha256)):
            if not _SHA256_RE.match(value):
                raise ValueError(f"{label} must be a 64-hex SHA-256: {value!r}")
        if "/" not in self.repo:
            raise ValueError(f"repo must be owner/name: {self.repo!r}")

    @property
    def archive_url(self) -> str:
        return f"https://codeload.github.com/{self.repo}/zip/{self.commit}"

    @property
    def source_url(self) -> str:
        return f"https://github.com/{self.repo}/tree/{self.commit}"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def payloads_from_archive(archive_bytes: bytes, spec: WorkSpec) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """Verify pinned archive hashes; return (payloads, evidence) by file name.

    `LICENSE.md` is required and hash-checked; production notes/colophon are
    retained when present. Raises ValueError on any mismatch or empty chapter.
    Pure in-memory operation (unit-testable offline).
    """
    spec.validate()
    if _sha256(archive_bytes) != spec.archive_sha256:
        raise ValueError(
            f"Archive SHA-256 {_sha256(archive_bytes)} does not match the pinned "
            f"{spec.archive_sha256} for {spec.repo}@{spec.commit}; refusing unpinned bytes.")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = archive.namelist()

        def find(suffix: str) -> str | None:
            return next((n for n in names if n.endswith("/" + suffix) or n == suffix), None)

        licence_name = find("LICENSE.md")
        if licence_name is None:
            raise ValueError("Pinned archive is missing LICENSE.md evidence.")
        evidence: dict[str, bytes] = {"LICENSE.md": archive.read(licence_name)}
        if _sha256(evidence["LICENSE.md"]) != spec.license_sha256:
            raise ValueError("Retained LICENSE.md does not match its pinned SHA-256.")
        for wanted in _OPTIONAL_EVIDENCE:
            found = find(wanted)
            if found is not None:
                evidence[Path(wanted).name] = archive.read(found)
        chapters = []
        for name in names:
            match = _CHAPTER_RE.search(name)
            if match:
                chapters.append((int(match.group(1)), name))
        if not chapters:
            raise ValueError("Pinned archive contains no chapter XHTML files.")
        payloads: dict[str, bytes] = {}
        for number, name in sorted(chapters):
            paragraphs = extract_paragraphs(archive.read(name).decode("utf-8"))
            if not paragraphs:
                raise ValueError(f"{name}: no paragraphs extracted; refusing partial corpus.")
            payloads[f"chapter-{number:02d}.txt"] = ("\n\n".join(paragraphs) + "\n").encode("utf-8")
    return payloads, evidence


def chapter_paragraphs_from_archive(archive_bytes: bytes, spec: WorkSpec) -> dict[int, list[str]]:
    """Verified archive -> {chapter_number: [paragraph, ...]} (for eval building)."""
    spec.validate()
    if _sha256(archive_bytes) != spec.archive_sha256:
        raise ValueError(
            f"Archive SHA-256 {_sha256(archive_bytes)} does not match the pinned "
            f"{spec.archive_sha256} for {spec.repo}@{spec.commit}; refusing unpinned bytes.")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        chapters: dict[int, list[str]] = {}
        for name in archive.namelist():
            match = _CHAPTER_RE.search(name)
            if match:
                chapters[int(match.group(1))] = extract_paragraphs(archive.read(name).decode("utf-8"))
    if not chapters:
        raise ValueError("Pinned archive contains no chapter XHTML files.")
    return dict(sorted(chapters.items()))


def register_rows(payloads: dict[str, bytes], spec: WorkSpec, *,
                  reviewer: str = "", review_date: str = "") -> list[dict[str, str]]:
    """Register rows for payloads; pending unless a human reviewer+date are
    supplied explicitly (never auto-approved)."""
    spec.validate()
    if bool(reviewer) != bool(review_date):
        raise ValueError("Pass both reviewer and review_date, or neither (pending).")
    status = "approved" if reviewer else "pending"
    rows: list[dict[str, str]] = []
    for index, file_name in enumerate(sorted(payloads), 1):
        number = int(re.search(r"chapter-(\d+)\.txt", file_name).group(1))  # type: ignore[union-attr]
        rows.append({
            "review_ref": f"review:{spec.dataset_name}/R-{index:04d}",
            "dataset_name": spec.dataset_name,
            "source_url": spec.source_url,
            "source_revision": spec.commit,
            "file_name": file_name,
            "document_id": f"{spec.document_prefix}:chapter-{number:02d}",
            "content_sha256": _sha256(payloads[file_name]),
            "licence_basis": spec.licence_basis,
            "evidence_location": spec.evidence_location,
            "human_verification_status": status,
            "reviewed_by": reviewer,
            "reviewed_on": review_date,
        })
    return rows


def write_generation(output_dir: Path, payloads: dict[str, bytes], evidence: dict[str, bytes],
                     spec: WorkSpec, *, reviewer: str = "", review_date: str = "") -> Path:
    payload_dir = output_dir / "payloads"
    evidence_dir = output_dir / "evidence"
    payload_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for file_name, data in sorted(payloads.items()):
        (payload_dir / file_name).write_bytes(data)
    for file_name, data in sorted(evidence.items()):
        (evidence_dir / file_name).write_bytes(data)
    register_path = output_dir / "permission_register.csv"
    with register_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=_REGISTER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(register_rows(payloads, spec, reviewer=reviewer, review_date=review_date))
    return register_path


def fetch_archive(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - caller-pinned commit URL
        return response.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name on GitHub, e.g. standardebooks/...")
    parser.add_argument("--commit", required=True, help="Full 40-hex pinned commit SHA.")
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--license-sha256", required=True)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--document-prefix", required=True, help="e.g. standardebooks:huckleberry-finn")
    parser.add_argument("--evidence-location", required=True, help="Repo-relative evidence path recorded in the register.")
    parser.add_argument("--licence-basis", required=True, help="Human-written licence basis text for register entries.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--archive", type=Path, default=None, help="Local pinned archive instead of downloading.")
    parser.add_argument("--reviewer", default="")
    parser.add_argument("--review-date", default="")
    args = parser.parse_args(argv)
    spec = WorkSpec(repo=args.repo, commit=args.commit, archive_sha256=args.archive_sha256,
                    license_sha256=args.license_sha256, dataset_name=args.dataset_name,
                    document_prefix=args.document_prefix,
                    evidence_location=args.evidence_location, licence_basis=args.licence_basis)
    archive_bytes = args.archive.read_bytes() if args.archive else fetch_archive(spec.archive_url)
    try:
        payloads, evidence = payloads_from_archive(archive_bytes, spec)
        register_path = write_generation(args.output_dir, payloads, evidence, spec,
                                         reviewer=args.reviewer, review_date=args.review_date)
    except (ValueError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    words = sum(len(data.decode("utf-8").split()) for data in payloads.values())
    print(f"Payloads: {len(payloads)} chapters, {words} words")
    print(f"Register: {register_path} (status: {'approved' if args.reviewer else 'pending'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
