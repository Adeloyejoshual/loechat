import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from merge_english_manifests import MANIFEST_FIELDS, merge_manifests
from validate_english_manifest import validate_english_manifest


def row(dataset, doc_id, category, content):
    return {
        "dataset_name": dataset,
        "document_id": doc_id,
        "source_category": category,
        "source_url": f"https://example.org/{doc_id}",
        "source_revision": "b" * 40,
        "file_name": f"{doc_id}.txt",
        "content_sha256": hashlib.sha256(content).hexdigest(),
        "language_code": "en",
        "source_encoding": "utf-8",
        "license": "CC BY 4.0",
        "permitted_use": "commercial",
        "attribution_required": "yes",
        "rights_review_status": "approved",
        "rights_reviewed_by": "human-reviewer",
        "rights_reviewed_on": "2026-12-19",
        "rights_review_notes": (
            "License verification: verified; scope=document; evidence=https://example.org/license\n"
            "Content completeness: complete; evidence=https://example.org/doc\n"
            "Third-party rights: none; evidence=https://example.org/doc\n"
            "Attribution verification: verified; evidence=https://example.org/doc\n"
            "Commercial training use: permitted; evidence=https://example.org/license"
        ),
        "split": "train",
        "notes": "Test fixture.",
    }


def write_source(root, name, doc_id, category, content):
    docs = root / f"{name}-docs"
    docs.mkdir()
    (docs / f"{doc_id}.txt").write_bytes(content)
    manifest = root / f"{name}.csv"
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerow(row(name, doc_id, category, content))
    return manifest, docs


class MergeEnglishManifestTests(unittest.TestCase):
    def test_merges_only_hash_verified_validated_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base_manifest, base_docs = write_source(
                root, "Dialogue Source", "dialogue-1", "natural_dialogue", b"Hello.\n"
            )
            extra_manifest, extra_docs = write_source(
                root, "Education Source", "education-1", "education", b"A lesson.\n"
            )
            output_manifest, output_docs = root / "merged.csv", root / "merged-docs"
            result = merge_manifests(
                base_manifest, base_docs, [(extra_manifest, extra_docs)],
                output_manifest, output_docs,
            )
            self.assertEqual(result["documents"], 2)
            self.assertEqual(result["source_count"], 2)
            self.assertEqual(validate_english_manifest(output_manifest)["documents"], 2)
            with output_manifest.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual({r["source_category"] for r in rows}, {"natural_dialogue", "education"})
            for record in rows:
                payload = (output_docs / record["file_name"]).read_bytes()
                self.assertEqual(hashlib.sha256(payload).hexdigest(), record["content_sha256"])

    def test_hash_mismatch_aborts_without_publishing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base_manifest, base_docs = write_source(
                root, "Dialogue Source", "dialogue-1", "natural_dialogue", b"Hello.\n"
            )
            extra_manifest, extra_docs = write_source(
                root, "Education Source", "education-1", "education", b"A lesson.\n"
            )
            (extra_docs / "education-1.txt").write_text("altered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                merge_manifests(base_manifest, base_docs, [(extra_manifest, extra_docs)],
                                root / "merged.csv", root / "merged-docs")
            self.assertFalse((root / "merged.csv").exists())
            self.assertFalse((root / "merged-docs").exists())

    def test_duplicate_document_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base_manifest, base_docs = write_source(
                root, "Dialogue Source", "shared-id", "natural_dialogue", b"Hello.\n"
            )
            extra_manifest, extra_docs = write_source(
                root, "Education Source", "shared-id", "education", b"A lesson.\n"
            )
            with self.assertRaisesRegex(ValueError, "Duplicate document_id"):
                merge_manifests(base_manifest, base_docs, [(extra_manifest, extra_docs)],
                                root / "merged.csv", root / "merged-docs")


if __name__ == "__main__":
    unittest.main()
