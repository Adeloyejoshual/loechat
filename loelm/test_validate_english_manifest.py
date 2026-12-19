import csv
import tempfile
import unittest
from pathlib import Path

from validate_english_manifest import validate_english_manifest

FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url", "source_revision",
    "file_name", "content_sha256", "language_code", "source_encoding", "license", "permitted_use",
    "attribution_required", "rights_review_status", "rights_reviewed_by",
    "rights_reviewed_on", "rights_review_notes", "split", "notes",
]


def record(**overrides):
    row = {
        "dataset_name": "Reviewed test corpus",
        "document_id": "doc-001",
        "source_category": "education",
        "source_url": "https://example.org/doc.txt",
        "source_revision": "sha256:0123456789abcdef",
        "file_name": "document.txt",
        "content_sha256": "a" * 64,
        "language_code": "en",
        "source_encoding": "utf-8",
        "license": "CC0 1.0 (document-level record)",
        "permitted_use": "public-domain",
        "attribution_required": "no",
        "rights_review_status": "approved",
        "rights_reviewed_by": "reviewer-name",
        "rights_reviewed_on": "2026-12-19",
        "rights_review_notes": "License verification: verified; scope=document; evidence=https://example.org/license\nContent completeness: complete; evidence=https://example.org/doc.txt\nThird-party rights: none; evidence=https://example.org/doc.txt\nAttribution verification: verified; evidence=https://example.org/doc.txt",
        "split": "train",
        "notes": "",
    }
    row.update(overrides)
    return row


class EnglishManifestTests(unittest.TestCase):
    def _write(self, path: Path, rows):
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    def test_validates_and_reports_category_counts_and_manifest_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            self._write(path, [record(), record(document_id="doc-002", file_name="second.txt",
                                               source_category="natural_dialogue")])
            report = validate_english_manifest(path)
            self.assertEqual(report["documents"], 2)
            self.assertEqual(report["category_document_counts"],
                             {"education": 1, "natural_dialogue": 1})
            self.assertEqual(len(report["manifest_sha256"]), 64)

    def test_rejects_unreviewed_license_non_english_or_evaluation_split(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            for override, expected in (
                ({"rights_review_status": "pending"}, "explicitly approved"),
                ({"language_code": "fr"}, "English-only"),
                ({"split": "test"}, "only split=train"),
            ):
                self._write(path, [record(**override)])
                with self.assertRaisesRegex(ValueError, expected):
                    validate_english_manifest(path)

    def test_rejects_missing_or_malformed_content_sha256(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            for digest in ("", "not-a-hash", "a" * 63, "g" * 64):
                self._write(path, [record(content_sha256=digest)])
                with self.assertRaisesRegex(ValueError, "content_sha256"):
                    validate_english_manifest(path)

    def test_empty_template_is_not_treated_as_a_dataset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.csv"
            self._write(path, [])
            with self.assertRaisesRegex(ValueError, "no document records"):
                validate_english_manifest(path)

    def test_rejects_unresolved_rights_and_incomplete_content_even_when_approved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            unresolved = record(rights_review_notes=(
                "License verification: verified; scope=document; evidence=https://example.org/license\n"
                "Content completeness: incomplete; evidence=https://example.org/doc.txt\n"
                "Third-party rights: none; evidence=https://example.org/doc.txt\n"
                "Attribution verification: verified; evidence=https://example.org/doc.txt"
            ))
            self._write(path, [unresolved])
            with self.assertRaisesRegex(ValueError, "unresolved rights or completeness"):
                validate_english_manifest(path)

    def test_rejects_public_domain_contradiction_and_unverified_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            self._write(path, [record(license="CC BY 4.0", permitted_use="public-domain")])
            with self.assertRaisesRegex(ValueError, "public-domain use conflicts"):
                validate_english_manifest(path)

            self._write(path, [record(permitted_use="permission-granted")])
            with self.assertRaisesRegex(ValueError, "separate grant reference"):
                validate_english_manifest(path)

    def test_rejects_source_or_collection_claim_without_per_document_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            self._write(path, [record(license="CC BY 4.0 (collection metadata; pending verification)")])
            with self.assertRaisesRegex(ValueError, "unresolved rights or completeness"):
                validate_english_manifest(path)


if __name__ == "__main__":
    unittest.main()
