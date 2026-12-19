import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from prepare_openstax import MANIFEST_FIELDS, prepare_openstax
from validate_english_manifest import validate_english_manifest


REVISION = "e" * 40
CNXML = b'''<?xml version="1.0" encoding="UTF-8"?>
<document xmlns="http://cnx.rice.edu/cnxml">
  <content><title>Functions</title><para>A function assigns each input exactly one output.</para>
  <para>For example, f of x equals x plus two.</para></content>
</document>'''


def review_row(status="approved", payload=CNXML):
    source = f"https://github.com/openstax/minibook/blob/{REVISION}/modules/m49334/index.cnxml"
    return {
        "dataset_name": "OpenStax Precalculus test fixture",
        "document_id": "m49334",
        "title": "Functions",
        "source_category": "education",
        "source_url": source,
        "source_revision": REVISION,
        "source_file": source,
        "record_sha256": hashlib.sha256(payload).hexdigest(),
        "language_code": "en",
        "declared_license": "CC BY 4.0 declared; fixture only",
        "reviewed_license": "CC BY 4.0" if status != "pending-human-review" else "",
        "permitted_use": "commercial" if status == "approved" else "",
        "attribution_required": "yes" if status != "pending-human-review" else "yes, pending verification",
        "rights_review_status": status,
        "rights_reviewed_by": "reviewer-test" if status != "pending-human-review" else "",
        "rights_reviewed_on": "2026-12-19" if status != "pending-human-review" else "",
        "rights_review_notes": "Fixture rights approval for tests." if status != "pending-human-review" else "",
        "acquisition_status": "metadata only",
    }


def write_queue(path, rows):
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class OpenStaxPreparerTests(unittest.TestCase):
    def test_pending_queue_refuses_before_fetch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.csv"
            write_queue(queue, [review_row("pending-human-review")])
            calls = []
            with self.assertRaisesRegex(ValueError, "rights review is pending"):
                prepare_openstax(queue, root / "docs", root / "manifest.csv",
                                 fetcher=lambda url: calls.append(url) or CNXML)
            self.assertEqual(calls, [])
            self.assertFalse((root / "docs").exists())

    def test_approved_file_is_hash_checked_converted_and_manifested(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.csv"
            write_queue(queue, [review_row()])
            calls = []
            result = prepare_openstax(queue, root / "docs", root / "manifest.csv",
                                      fetcher=lambda url: calls.append(url) or CNXML)
            self.assertEqual(result["documents"], 1)
            self.assertEqual(len(calls), 1)
            text = (root / "docs" / "openstax-m49334.txt").read_text(encoding="utf-8")
            self.assertIn("A function assigns each input", text)
            self.assertIn("f of x equals x plus two", text)
            report = validate_english_manifest(root / "manifest.csv")
            self.assertEqual(report["documents"], 1)
            with (root / "manifest.csv").open(encoding="utf-8", newline="") as handle:
                output = next(csv.DictReader(handle))
            self.assertEqual(output["rights_review_status"], "approved")
            self.assertEqual(output["split"], "train")

    def test_hash_mismatch_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.csv"
            row = review_row()
            row["record_sha256"] = "0" * 64
            write_queue(queue, [row])
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                prepare_openstax(queue, root / "docs", root / "manifest.csv",
                                 fetcher=lambda _url: CNXML)
            self.assertFalse((root / "docs").exists())
            self.assertFalse((root / "manifest.csv").exists())

    def test_excluded_rows_are_never_fetched(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.csv"
            write_queue(queue, [review_row("excluded")])
            calls = []
            with self.assertRaisesRegex(ValueError, "No OpenStax documents are approved"):
                prepare_openstax(queue, root / "docs", root / "manifest.csv",
                                 fetcher=lambda url: calls.append(url) or CNXML)
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
