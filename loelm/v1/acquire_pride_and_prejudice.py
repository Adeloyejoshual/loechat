"""Acquire Pride and Prejudice (Standard Ebooks) as a pinned, evidenced corpus.

Source (independently evidenced, not self-asserted): the Standard Ebooks
edition of Jane Austen's *Pride and Prejudice* at a pinned GitHub commit.
The archive contains the upstream `LICENSE.md` (source text believed in the
United States public domain; the edition contributors' contributions are
dedicated worldwide under CC0 1.0), the edition `production-notes.md`, and
the ebook colophon (full provenance: Austen 1813 -> Distributed Proofreaders
transcription for Project Gutenberg -> Standard Ebooks edition). This
script retains those evidence files byte-for-byte, extracts chapter
paragraphs from the XHTML, and writes exact payloads + a permission
register. It never approves anything by itself: register entries are
written `pending` unless a human reviewer and review date are supplied
explicitly via `--reviewer`/`--review-date` after licence review (see
`acquired_dataset/LICENCE_REVIEW.md`). Approval is never derived from the
licence label or any metadata.

Extraction rule (deterministic): for each `src/epub/text/chapter-N.xhtml`
in numeric order, take the text of every `<p>` element (HTML entities
decoded, whitespace runs collapsed to single spaces, stripped; headings,
titlepage, colophon, and table of contents are not payloads), join
paragraphs with a blank line, and terminate with one newline. Document
identity is `standardebooks:pride-and-prejudice:chapter-NN`; the payload
hash is the SHA-256 of those exact UTF-8 bytes.

The archive download is pinned by commit and SHA-256 and fails closed on
any mismatch. Use `--archive PATH` to supply an already-downloaded archive
of exactly the pinned commit (still hash-verified).

No training is performed by this script. Output is a new generation
directory; point dataset preparation at it only after human licence
review, pinning (`reproducible_build.py pin`), and rebuild comparison.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sys
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

REPO = "standardebooks/jane-austen_pride-and-prejudice"
COMMIT = "91ffbebc833e7e4d06730afbb81a6024dc92e7cc"
ARCHIVE_URL = f"https://codeload.github.com/{REPO}/zip/{COMMIT}"
ARCHIVE_SHA256 = "4960ccb39fe118511108f44a64577b467736f7cc1698f61e6f8e84a1601f05c2"
LICENSE_SHA256 = "d43a48ec63e94be9703699b5725bf301d8890c72f3b2038142a55b834837fb19"
SOURCE_URL = f"https://github.com/{REPO}/tree/{COMMIT}"
DATASET_NAME = "standardebooks-pride-and-prejudice"
EVIDENCE_LOCATION = "loelm/v1/acquired_dataset/evidence/LICENSE.md"
LICENCE_BASIS = (
    "Jane Austen (d. 1817), first published 1813 - public-domain text; "
    "Standard Ebooks edition contributions dedicated under CC0 1.0 "
    "(evidence/LICENSE.md retained byte-for-byte from the pinned commit). "
    "See LICENCE_REVIEW.md for the human permitted-use review."
)

_CHAPTER_RE = re.compile(r"(?:^|/)chapter-(\d+)\.xhtml$")
_EVIDENCE_FILES = ("LICENSE.md", "production-notes.md", "src/epub/text/colophon.xhtml")
_REGISTER_FIELDS = (
    "review_ref", "dataset_name", "source_url", "source_revision", "file_name",
    "document_id", "content_sha256", "licence_basis", "evidence_location",
    "human_verification_status", "reviewed_by", "reviewed_on",
)


class ParagraphExtractor(HTMLParser):
    """Collect the text of every <p> element, whitespace-collapsed."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._depth = 0
        self._current: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "p":
            if self._depth == 0:
                self._current = []
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                text = " ".join("".join(self._current).split())
                if text:
                    self.paragraphs.append(text)

    def handle_data(self, data: str) -> None:
        if self._depth:
            self._current.append(data)


def extract_paragraphs(xhtml_text: str) -> list[str]:
    parser = ParagraphExtractor()
    parser.feed(xhtml_text)
    parser.close()
    return parser.paragraphs


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def payloads_from_archive(archive_bytes: bytes) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """Verify the pinned archive and return (payloads, evidence) by file name.

    Raises ValueError on any hash mismatch, missing file, or empty chapter.
    Pure in-memory operation (no network, no writes) so it is unit-testable.
    """
    if _sha256(archive_bytes) != ARCHIVE_SHA256:
        raise ValueError(
            f"Archive SHA-256 {_sha256(archive_bytes)} does not match the pinned "
            f"{ARCHIVE_SHA256} for {REPO}@{COMMIT}; refusing to use unpinned bytes.")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = archive.namelist()
        evidence: dict[str, bytes] = {}
        for wanted in _EVIDENCE_FILES:
            match = next((n for n in names if n.endswith("/" + wanted) or n == wanted), None)
            if match is None:
                raise ValueError(f"Pinned archive is missing evidence file {wanted!r}.")
            evidence[Path(wanted).name] = archive.read(match)
        if _sha256(evidence["LICENSE.md"]) != LICENSE_SHA256:
            raise ValueError("Retained LICENSE.md does not match its pinned SHA-256.")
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
            text = "\n\n".join(paragraphs) + "\n"
            payloads[f"chapter-{number:02d}.txt"] = text.encode("utf-8")
    return payloads, evidence


def register_rows(payloads: dict[str, bytes], *, reviewer: str = "", review_date: str = "") -> list[dict[str, str]]:
    """Permission-register rows for the payloads. Pending unless a human
    reviewer and date are supplied explicitly; never auto-approved."""
    if bool(reviewer) != bool(review_date):
        raise ValueError("Pass both --reviewer and --review-date, or neither (pending).")
    status = "approved" if reviewer else "pending"
    rows: list[dict[str, str]] = []
    for index, file_name in enumerate(sorted(payloads), 1):
        number = int(re.search(r"chapter-(\d+)\.txt", file_name).group(1))  # type: ignore[union-attr]
        rows.append({
            "review_ref": f"review:standardebooks-pride-and-prejudice/R-{index:04d}",
            "dataset_name": DATASET_NAME,
            "source_url": SOURCE_URL,
            "source_revision": COMMIT,
            "file_name": file_name,
            "document_id": f"standardebooks:pride-and-prejudice:chapter-{number:02d}",
            "content_sha256": _sha256(payloads[file_name]),
            "licence_basis": LICENCE_BASIS,
            "evidence_location": EVIDENCE_LOCATION,
            "human_verification_status": status,
            "reviewed_by": reviewer,
            "reviewed_on": review_date,
        })
    return rows


def write_generation(output_dir: Path, payloads: dict[str, bytes], evidence: dict[str, bytes],
                     *, reviewer: str = "", review_date: str = "") -> Path:
    """Write payloads/, evidence/, and permission_register.csv. Returns the
    register path. Approval fields are written only when a human reviewer
    deliberately supplied them (see module docstring)."""
    payload_dir = output_dir / "payloads"
    evidence_dir = output_dir / "evidence"
    payload_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for file_name, data in sorted(payloads.items()):
        (payload_dir / file_name).write_bytes(data)
    for file_name, data in sorted(evidence.items()):
        (evidence_dir / file_name).write_bytes(data)
    register_path = output_dir / "permission_register.csv"
    # newline="" + lineterminator="\n" keeps writing byte-stable, matching
    # the register format the loader and pin tool consume.
    with register_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=_REGISTER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(register_rows(payloads, reviewer=reviewer, review_date=review_date))
    return register_path


def fetch_archive(url: str = ARCHIVE_URL) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - pinned URL constant
        return response.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Generation directory to write payloads/, evidence/, permission_register.csv into.")
    parser.add_argument("--archive", type=Path, default=None,
                        help="Use an already-downloaded archive of the pinned commit instead of downloading.")
    parser.add_argument("--reviewer", default="",
                        help="Human reviewer name; recorded only together with --review-date, after licence review.")
    parser.add_argument("--review-date", default="", help="Review date (YYYY-MM-DD).")
    args = parser.parse_args(argv)
    archive_bytes = args.archive.read_bytes() if args.archive else fetch_archive()
    try:
        payloads, evidence = payloads_from_archive(archive_bytes)
        register_path = write_generation(
            args.output_dir, payloads, evidence,
            reviewer=args.reviewer, review_date=args.review_date)
    except (ValueError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    words = sum(len(data.decode("utf-8").split()) for data in payloads.values())
    print(f"Payloads: {len(payloads)} chapters, {words} words")
    print(f"Register: {register_path} (status: {'approved' if args.reviewer else 'pending'})")
    print("Next steps (human): LICENCE_REVIEW, pin, build twice, compare. See acquired_dataset/README.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
