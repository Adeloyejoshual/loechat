import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from prepare_lin_says_dialogue import prepare_approved_dialogue
from validate_english_manifest import validate_english_manifest

QUEUE_FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url", "source_revision",
    "source_file", "record_sha256", "source_file_sha256", "language_code", "level", "topic",
    "declared_license", "reviewed_license", "permitted_use", "attribution_required",
    "rights_review_status", "rights_reviewed_by", "rights_reviewed_on", "rights_review_notes",
]


def source_record(record_id, topic, level):
    return {
        "id": record_id,
        "url": f"https://example.org/scenes/{record_id}",
        "topic": topic,
        "level": level,
        "lines": [
            {"speaker": "Lin", "en": "Hello there."},
            {"speaker": "Other", "en": "Hi. How can I help?"},
        ],
    }


def build_fixture(root, approved=True):
    records = [
        source_record("scene-daily", "daily", "beginner"),
        source_record("scene-social", "social", "intermediate"),
    ]
    source = root / "source.jsonl"
    lines = [json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in records]
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    source.write_bytes(raw)
    file_hash = hashlib.sha256(raw).hexdigest()
    rows = []
    for record, line in zip(records, lines):
        rows.append({
            "dataset_name": "Dialogue review fixture",
            "document_id": record["id"],
            "source_category": "natural_dialogue",
            "source_url": record["url"],
            "source_revision": "a" * 40,
            "source_file": "https://example.org/pinned/scenes.jsonl",
            "record_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
            "source_file_sha256": file_hash,
            "language_code": "en",
            "level": record["level"],
            "topic": record["topic"],
            "declared_license": "CC BY 4.0 (test fixture)",
            "reviewed_license": "CC BY 4.0" if approved else "",
            "permitted_use": "commercial" if approved else "",
            "attribution_required": "yes" if approved else "yes, pending verification",
            "rights_review_status": "approved" if approved else "pending-human-review",
            "rights_reviewed_by": "reviewer-1" if approved else "",
            "rights_reviewed_on": "2026-12-19" if approved else "",
            "rights_review_notes": (
                "License verification: verified; scope=document; evidence=https://example.org/license\n"
                "Content completeness: complete; evidence=https://example.org/source\n"
                "Third-party rights: none; evidence=https://example.org/source\n"
                "Attribution verification: verified; evidence=https://example.org/source\n"
                "Commercial training use: permitted; evidence=https://example.org/license"
            ) if approved else "",
        })
    queue = root / "queue.csv"
    with queue.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=QUEUE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return source, queue, raw


class PrepareApprovedDialogueTests(unittest.TestCase):
    def test_pending_rights_rows_refuse_export_without_creating_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root, approved=False)
            output, manifest = root / "docs", root / "candidate.csv"
            with self.assertRaisesRegex(ValueError, "must be approved"):
                prepare_approved_dialogue(source, queue, output, manifest)
            self.assertFalse(output.exists())
            self.assertFalse(manifest.exists())

    def test_exports_only_approved_records_with_hashes_and_valid_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            output, manifest = root / "docs", root / "candidate.csv"
            report = prepare_approved_dialogue(source, queue, output, manifest)
            self.assertEqual(report["documents"], 2)
            self.assertEqual(report["utterances"], 4)
            self.assertTrue((output / "scene-daily.txt").is_file())
            self.assertIn("Lin: Hello there.", (output / "scene-daily.txt").read_text())
            validation = validate_english_manifest(manifest)
            self.assertEqual(validation["documents"], 2)
            with manifest.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            for row in rows:
                actual = hashlib.sha256((output / row["file_name"]).read_bytes()).hexdigest()
                self.assertEqual(row["content_sha256"], actual)
                self.assertIn("creativecommons.org/licenses/by/4.0/", row["notes"])
                self.assertIn("English-only extraction", row["notes"])

    def test_source_file_hash_mismatch_refuses_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            source.write_bytes(source.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "Source file SHA-256 mismatch"):
                prepare_approved_dialogue(source, queue, root / "docs", root / "candidate.csv")
            self.assertFalse((root / "docs").exists())

    def test_filtered_input_accepts_only_reviewed_records_and_records_its_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            lines = source.read_bytes().splitlines()
            source.write_bytes(b"\n".join(reversed(lines)) + b"\n")
            report = prepare_approved_dialogue(
                source, queue, root / "docs", root / "candidate.csv",
                allow_filtered_source=True,
            )
            self.assertTrue(report["filtered_input"])
            self.assertNotEqual(report["input_jsonl_sha256"], report["upstream_source_file_sha256"])
            self.assertEqual(report["documents"], 2)

    def test_filtered_input_rejects_unreviewed_extra_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            extra = source_record("unreviewed-extra", "daily", "beginner")
            extra_line = json.dumps(extra, ensure_ascii=False, separators=(",", ":"))
            source.write_bytes(source.read_bytes() + (extra_line + "\n").encode("utf-8"))
            with self.assertRaisesRegex(ValueError, "exactly the reviewed queue IDs"):
                prepare_approved_dialogue(
                    source, queue, root / "docs", root / "candidate.csv",
                    allow_filtered_source=True,
                )
            self.assertFalse((root / "docs").exists())
            self.assertFalse((root / "candidate.csv").exists())

    def test_record_hash_mismatch_refuses_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            with queue.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            rows[0]["record_sha256"] = "0" * 64
            with queue.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=QUEUE_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "record SHA-256"):
                prepare_approved_dialogue(source, queue, root / "docs", root / "candidate.csv")
            self.assertFalse((root / "docs").exists())

    def test_rejects_unsafe_document_id_before_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            with queue.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            rows[0]["document_id"] = "../escape"
            with queue.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=QUEUE_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "not safe"):
                prepare_approved_dialogue(source, queue, root / "docs", root / "candidate.csv")
            self.assertFalse((root / "docs").exists())

    def test_refuses_to_overwrite_existing_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, queue, _ = build_fixture(root)
            output = root / "docs"
            output.mkdir()
            with self.assertRaises(FileExistsError):
                prepare_approved_dialogue(source, queue, output, root / "candidate.csv")


if __name__ == "__main__":
    unittest.main()
