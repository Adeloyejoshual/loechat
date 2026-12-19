"""Build reproducible English train/test text from a pinned classics corpus.

The downloaded source corpus is an input, never modified or uploaded. This
script retains work-level provenance in a JSON report and holds out one whole
book so evaluation does not reuse the training text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

try:
    from .prepare_data import prepare_corpus
except ImportError:
    from prepare_data import prepare_corpus

DEFAULT_TEST_TITLE = "Anne of Green Gables"
LICENSE_MARKERS = ("CC0 1.0", "public domain in the United States")


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_") or "book"


def _body(markdown: str, path: Path) -> str:
    if not markdown.startswith("---\n"):
        raise ValueError(f"Expected YAML frontmatter in corpus book: {path}")
    end = markdown.find("\n---\n", 4)
    if end < 0:
        raise ValueError(f"Unclosed YAML frontmatter in corpus book: {path}")
    text = markdown[end + 5:].strip()
    if not text:
        raise ValueError(f"Corpus book has no body text: {path}")
    return text + "\n"


def build_corpora(corpus_root: Path, output_dir: Path,
                  test_title: str = DEFAULT_TEST_TITLE) -> dict:
    corpus_root = corpus_root.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    license_path = corpus_root / "LICENSE-CONTENT.md"
    manifest_path = corpus_root / "manifest.json"
    if not license_path.is_file() or not manifest_path.is_file():
        raise ValueError("Corpus root must contain LICENSE-CONTENT.md and manifest.json.")
    license_text = license_path.read_text(encoding="utf-8")
    if not all(marker.casefold() in license_text.casefold() for marker in LICENSE_MARKERS):
        raise ValueError("Corpus license did not match the reviewed CC0/public-domain terms.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    books = [book for book in manifest.get("books", [])
             if str(book.get("locale", "")).startswith("en-")]
    held_out = [book for book in books if book.get("title") == test_title]
    if len(held_out) != 1:
        raise ValueError(f"Expected exactly one held-out English work named {test_title!r}.")
    if len(books) < 3:
        raise ValueError("At least three modern-English works are required.")

    output_dir.mkdir(parents=True, exist_ok=True)
    temporary_root = Path(tempfile.mkdtemp(prefix="loelm-classics-", dir=output_dir))
    try:
        train_files: list[Path] = []
        test_files: list[Path] = []
        rows = []
        seen_paths: set[str] = set()
        seen_documents: set[str] = set()
        for book in sorted(books, key=lambda row: row["path"]):
            rel_path = Path(book["path"])
            if rel_path.is_absolute() or ".." in rel_path.parts or rel_path.parts[0] != "books":
                raise ValueError(f"Unsafe corpus path in manifest: {book['path']!r}")
            source = (corpus_root / rel_path).resolve()
            if not source.is_relative_to(corpus_root) or not source.is_file():
                raise ValueError(f"Manifest book is missing or outside corpus: {book['path']}")
            if str(source) in seen_paths:
                raise ValueError(f"Duplicate corpus path: {book['path']}")
            seen_paths.add(str(source))
            destination = temporary_root / ("test" if book["title"] == test_title else "train")
            destination.mkdir(parents=True, exist_ok=True)
            text_path = destination / f"{_slug(book['title'])}.txt"
            document = _body(source.read_text(encoding="utf-8"), source)
            normalized_hash = hashlib.sha256(" ".join(document.split()).casefold().encode("utf-8")).hexdigest()
            if normalized_hash in seen_documents:
                raise ValueError(f"Duplicate document content in source manifest: {book['path']}")
            seen_documents.add(normalized_hash)
            split = "test" if book["title"] == test_title else "train"
            document_id = hashlib.sha256(book["path"].encode("utf-8")).hexdigest()[:12]
            text_path.write_text(
                f"<|document id={document_id}|>\n\n{document}", encoding="utf-8"
            )
            (test_files if split == "test" else train_files).append(text_path)
            rows.append({
                "document_id": document_id,
                "title": book.get("title", ""),
                "author": book.get("author", ""),
                "locale": book.get("locale", ""),
                "publication_year": book.get("year"),
                "source": book.get("source", ""),
                "source_url": book.get("source_url", ""),
                "license": book.get("license", "Not specified in source manifest"),
                "source_path": book["path"],
                "normalized_content_sha256": normalized_hash,
                "split": split,
            })

        train_summary = prepare_corpus(train_files, output_dir / "training.txt")
        test_summary = prepare_corpus(test_files, output_dir / "test.txt")
        report = {
            "dataset": "tideswellgroup/multilingual-classics-markdown",
            "source_revision": "9b46e42725b2a7409d057eed93498682a3801099",
            "source_url": "https://github.com/tideswellgroup/multilingual-classics-markdown",
            "license": "CC0 1.0 collection; underlying works declared public domain in the United States",
            "jurisdiction_note": "Verify underlying work and edition rights for every deployment jurisdiction; the source's CC0 dedication cannot waive rights it does not hold.",
            "train": train_summary,
            "test": test_summary,
            "books": rows,
        }
        manifest_out = output_dir / "corpus_report.json"
        manifest_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["training_sha256"] = hashlib.sha256((output_dir / "training.txt").read_bytes()).hexdigest()
        report["test_sha256"] = hashlib.sha256((output_dir / "test.txt").read_bytes()).hexdigest()
        manifest_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        shutil.rmtree(temporary_root, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-root", type=Path, required=True,
                        help="Extracted multilingual-classics-markdown repository root.")
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/classics"))
    parser.add_argument("--test-title", default=DEFAULT_TEST_TITLE,
                        help="English book to exclude from training and reserve for testing.")
    args = parser.parse_args()
    try:
        report = build_corpora(args.corpus_root, args.output_dir, args.test_title)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise SystemExit(f"Classics corpus preparation error: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
