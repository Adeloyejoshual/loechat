"""Assess structural readiness of a rights-reviewed English candidate manifest.

This does not determine whether a source is legally cleared, a dataset is useful,
or a corpus is statistically balanced. Human review and project-level corpus gates
remain mandatory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from validate_english_manifest import CATEGORIES, validate_english_manifest


def assess_candidate_readiness(manifest_path: Path, documents_dir: Path) -> dict[str, Any]:
    validation = validate_english_manifest(manifest_path)
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    category_docs: Counter[str] = Counter()
    category_words: Counter[str] = Counter()
    source_docs: Counter[str] = Counter()
    missing_files: list[str] = []
    hash_mismatches: list[str] = []
    for row in rows:
        category = row["source_category"]
        category_docs[category] += 1
        source_docs[row["dataset_name"]] += 1
        path = documents_dir / row["file_name"]
        if not path.is_file():
            missing_files.append(row["file_name"])
            continue
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != row["content_sha256"].lower():
            hash_mismatches.append(row["file_name"])
            continue
        try:
            words = content.decode("utf-8").split()
        except UnicodeDecodeError:
            hash_mismatches.append(row["file_name"] + " (not UTF-8)")
            continue
        category_words[category] += len(words)

    missing_categories = sorted(CATEGORIES - set(category_docs))
    total_words = sum(category_words.values())
    source_count = len(source_docs)
    complete_coverage = not missing_categories
    verified_text = not missing_files and not hash_mismatches
    # Two+ sources is a simple diversity floor; numeric source/token caps still
    # require a human-set policy once the actual source inventory is known.
    source_diversity = source_count >= 2
    structurally_ready = complete_coverage and verified_text and source_diversity

    return {
        "manifest": str(manifest_path),
        "manifest_sha256": validation["manifest_sha256"],
        "documents": len(rows),
        "source_count": source_count,
        "category_document_counts": dict(sorted(category_docs.items())),
        "category_whitespace_word_counts": dict(sorted(category_words.items())),
        "category_whitespace_word_shares": {
            category: round(count / total_words, 4) if total_words else 0.0
            for category, count in sorted(category_words.items())
        },
        "missing_categories": missing_categories,
        "missing_text_files": missing_files,
        "text_hash_mismatches": hash_mismatches,
        "checks": {
            "complete_six_category_coverage": complete_coverage,
            "at_least_two_sources": source_diversity,
            "all_text_present_and_hash_verified": verified_text,
        },
        "structurally_ready_for_next_review_gate": structurally_ready,
        "not_assessed": [
            "legal clearance beyond manifest declarations",
            "instruction/conversation quality and diversity",
            "minimum corpus size or numeric source/token caps",
            "document-disjoint train/validation policy",
            "independent human evaluation review",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--documents-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = assess_candidate_readiness(args.manifest, args.documents_dir)
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"Candidate readiness assessment failed: {error}") from error
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["structurally_ready_for_next_review_gate"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
