"""Prepare a clean, deduplicated UTF-8 text corpus for LoeLM.

This utility does not download data or upload files. It only reads local .txt
files and writes one local corpus file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from typing import Iterable

try:
    from .data_isolation import reject_experimental_training_input
except ImportError:
    from data_isolation import reject_experimental_training_input

DEFAULT_MAX_FILES = 500
DEFAULT_MAX_BYTES = 100 * 1024 * 1024


def strip_gutenberg_boilerplate(text: str) -> str:
    """Remove Project Gutenberg's wrapper while retaining the actual book text."""
    lines = text.splitlines()
    start = next(
        (i for i, line in enumerate(lines)
         if "*** START OF " in line.upper() and "PROJECT GUTENBERG EBOOK" in line.upper()),
        None,
    )
    end = next(
        (i for i, line in enumerate(lines)
         if "*** END OF " in line.upper() and "PROJECT GUTENBERG EBOOK" in line.upper()),
        None,
    )
    if start is not None and end is not None and end > start:
        return "\n".join(lines[start + 1:end])
    return text


def normalize_text(text: str) -> str:
    """Remove recognized Gutenberg wrappers, normalize Unicode and tidy whitespace."""
    text = text.lstrip("\ufeff")
    text = strip_gutenberg_boilerplate(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = unicodedata.normalize("NFC", text)
    lines = [line.strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    paragraphs = [part.strip() for part in cleaned.split("\n\n") if part.strip()]
    return "\n\n".join(paragraphs)


def discover_text_files(inputs: Iterable[Path], output: Path, max_files: int) -> list[Path]:
    output_resolved = output.resolve()
    found: set[Path] = set()

    for source in inputs:
        source = source.expanduser()
        if not source.exists():
            raise FileNotFoundError(f"Input path does not exist: {source}")
        if source.is_symlink():
            raise ValueError(f"Symbolic-link inputs are not supported: {source}")
        if source.is_file():
            candidates = [source] if source.suffix.lower() == ".txt" else []
        elif source.is_dir():
            candidates = sorted(
                path for path in source.rglob("*.txt")
                if path.is_file() and not path.is_symlink()
            )
        else:
            raise ValueError(f"Input must be a .txt file or directory: {source}")

        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved == output_resolved:
                continue
            found.add(resolved)
            if len(found) > max_files:
                raise ValueError(
                    f"Found more than {max_files} text files. Increase --max-files "
                    "only if you intended to process this many files."
                )

    return sorted(found, key=lambda item: str(item).casefold())


def prepare_corpus(
    inputs: Iterable[Path],
    output: Path,
    max_files: int = DEFAULT_MAX_FILES,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> dict:
    output = output.expanduser()
    inputs = list(inputs)
    for source in inputs:
        reject_experimental_training_input(source, "production corpus-preparation input")
    files = discover_text_files(inputs, output, max_files)
    if not files:
        raise ValueError("No .txt input files were found.")

    total_bytes = sum(path.stat().st_size for path in files)
    if total_bytes > max_bytes:
        raise ValueError(
            f"Input files total {total_bytes} bytes, above the {max_bytes}-byte "
            "limit. Use --max-bytes to raise the limit deliberately."
        )

    seen_paragraphs: set[str] = set()
    seen_documents: set[str] = set()
    kept: list[str] = []
    original_characters = 0
    removed_duplicates = 0
    duplicate_documents = 0
    document_records = []
    kept_paragraph_count = 0

    for path in files:
        raw = path.read_text(encoding="utf-8-sig")
        original_characters += len(raw)
        normalized = normalize_text(raw)
        if not normalized:
            continue
        pieces = normalized.split("\n\n")
        provided_id = re.fullmatch(r"<\|document id=([A-Za-z0-9_-]+)\|>", pieces[0])
        if provided_id:
            document_id = provided_id.group(1)
            normalized = "\n\n".join(pieces[1:]).strip()
            if not normalized:
                continue
        else:
            normalized = normalized.strip()
        document_hash = hashlib.sha256(
            " ".join(normalized.split()).casefold().encode("utf-8")
        ).hexdigest()
        if document_hash in seen_documents:
            duplicate_documents += 1
            continue
        seen_documents.add(document_hash)
        if not provided_id:
            document_id = hashlib.sha256(
                f"{path.name}\0{document_hash}".encode("utf-8")
            ).hexdigest()[:12]
        kept.append(f"<|document id={document_id}|>")
        document_records.append({
            "document_id": document_id,
            "source_file": path.name,
            "content_sha256": document_hash,
            "normalized_characters": len(normalized),
            "split": "unspecified",
        })
        for paragraph in normalized.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if paragraph in seen_paragraphs:
                removed_duplicates += 1
                continue
            seen_paragraphs.add(paragraph)
            kept.append(paragraph)
            kept_paragraph_count += 1

    corpus = "\n\n".join(kept).strip()
    if not corpus:
        raise ValueError("The input files contain no usable text after normalization.")

    output.parent.mkdir(parents=True, exist_ok=True)
    # Write beside the destination, then atomically replace it.
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=output.parent, prefix=f".{output.name}.", suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(corpus)
            handle.write("\n")
        os.replace(temporary_path, output)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

    output_characters = len(corpus)
    return {
        "input_files": len(files),
        "input_bytes": total_bytes,
        "original_characters": original_characters,
        "output_characters": output_characters,
        "documents_kept": len(document_records),
        "duplicate_documents_removed": duplicate_documents,
        "paragraphs_kept": kept_paragraph_count,
        "duplicate_paragraphs_removed": removed_duplicates,
        "document_records": document_records,
        "output_bytes": output.stat().st_size,
        "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "output": str(output.resolve()),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Normalize and deduplicate local UTF-8 .txt files for LoeLM."
    )
    parser.add_argument(
        "--input", nargs="+", required=True, type=Path,
        help="One or more .txt files or directories to scan recursively.",
    )
    parser.add_argument(
        "--output", required=True, type=Path,
        help="Destination corpus .txt file. It must not be an input file.",
    )
    parser.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.max_files < 1 or args.max_bytes < 1:
        raise SystemExit("--max-files and --max-bytes must be positive integers.")
    try:
        summary = prepare_corpus(args.input, args.output, args.max_files, args.max_bytes)
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"Corpus preparation failed: {error}") from error
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
