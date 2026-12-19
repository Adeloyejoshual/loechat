import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from check_candidate_readiness import assess_candidate_readiness


FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url",
    "source_revision", "file_name", "content_sha256", "language_code",
    "source_encoding", "license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
    "rights_review_notes", "split", "notes",
]


def row_for(content: bytes) -> dict[str, str]:
    return {
        "dataset_name": "Reviewed dialogue sample",
        "document_id": "dialogue-1",
        "source_category": "natural_dialogue",
        "source_url": "https://example.org/dialogue-1",
        "source_revision": "a" * 40,
        "file_name": "dialogue-1.txt",
        "content_sha256": hashlib.sha256(content).hexdigest(),
        "language_code": "en",
        "source_encoding": "utf-8",
        "license": "CC BY 4.0",
        "permitted_use": "commercial",
        "attribution_required": "yes",
        "rights_review_status": "approved",
        "rights_reviewed_by": "reviewer-test",
        "rights_reviewed_on": "2026-12-19",
        "rights_review_notes": (
            "License verification: verified; scope=document; evidence=https://example.org/license\n"
            "Content completeness: complete; evidence=https://example.org/dialogue-1\n"
            "Third-party rights: none; evidence=https://example.org/dialogue-1\n"
            "Attribution verification: verified; evidence=https://example.org/dialogue-1\n"
            "Commercial training use: permitted; evidence=https://example.org/license"
        ),
        "split": "train",
        "notes": "Fixture.",
    }


class CandidateReadinessTests(unittest.TestCase):
    def _fixture(self, payload: bytes):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        documents = root / "documents"
        documents.mkdir()
        (documents / "dialogue-1.txt").write_bytes(payload)
        manifest = root / "manifest.csv"
        with manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerow(row_for(payload))
        return temp, manifest, documents

    def test_partial_one_category_seed_is_not_structurally_ready(self):
        payload = b"<|document id=dialogue-1|>\n\nHello there.\n"
        temp, manifest, documents = self._fixture(payload)
        with temp:
            result = assess_candidate_readiness(manifest, documents)
        self.assertFalse(result["structurally_ready_for_next_review_gate"])
        self.assertEqual(result["missing_categories"], [
            "education", "general_english", "history_general_knowledge",
            "question_answer", "science_technology",
        ])
        self.assertTrue(result["checks"]["all_text_present_and_hash_verified"])
        self.assertFalse(result["checks"]["at_least_two_sources"])

    def test_reports_mismatched_local_text_hash(self):
        payload = b"<|document id=dialogue-1|>\n\nHello there.\n"
        temp, manifest, documents = self._fixture(payload)
        with temp:
            (documents / "dialogue-1.txt").write_text("changed", encoding="utf-8")
            result = assess_candidate_readiness(manifest, documents)
        self.assertEqual(result["text_hash_mismatches"], ["dialogue-1.txt"])
        self.assertFalse(result["checks"]["all_text_present_and_hash_verified"])

    def test_reports_missing_document_text(self):
        payload = b"<|document id=dialogue-1|>\n\nHello there.\n"
        temp, manifest, documents = self._fixture(payload)
        with temp:
            (documents / "dialogue-1.txt").unlink()
            result = assess_candidate_readiness(manifest, documents)
        self.assertEqual(result["missing_text_files"], ["dialogue-1.txt"])
        self.assertFalse(result["checks"]["all_text_present_and_hash_verified"])


if __name__ == "__main__":
    unittest.main()
