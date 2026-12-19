import csv
import base64
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from prepare_openstax import fetch_github_file, prepare_openstax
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
        "rights_review_notes": (
            "License verification: verified; scope=chapter; evidence=https://example.org/license\n"
            "Content completeness: complete; evidence=https://example.org/chapter\n"
            "Third-party rights: none; evidence=https://example.org/chapter\n"
            "Attribution verification: verified; evidence=https://example.org/chapter\n"
            "Commercial training use: permitted; evidence=https://example.org/license"
        ) if status != "pending-human-review" else "",
        "acquisition_status": "metadata only",
    }


def write_queue(path, rows):
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class OpenStaxPreparerTests(unittest.TestCase):
    def test_github_fetch_uses_pinned_api_blob_and_decodes_wrapped_base64(self):
        raw = b"<xml/>"
        encoded = base64.b64encode(raw).decode("ascii")
        payload = json.dumps({"encoding": "base64", "content": encoded[:4] + "\n" + encoded[4:]}).encode()
        with patch("prepare_openstax.urllib.request.urlopen", return_value=io.BytesIO(payload)) as opener:
            url = f"https://github.com/openstax/minibook/blob/{REVISION}/modules/m49334/index.cnxml"
            self.assertEqual(fetch_github_file(url), raw)
            requested = opener.call_args.args[0].full_url
            self.assertIn("api.github.com/repos/openstax/minibook/contents/modules/m49334/index.cnxml", requested)
            self.assertIn(f"ref={REVISION}", requested)

    def test_github_fetch_rejects_non_openstax_url(self):
        with patch("prepare_openstax.urllib.request.urlopen") as opener:
            with self.assertRaisesRegex(ValueError, "outside the pinned OpenStax"):
                fetch_github_file("https://github.com/other/repo/blob/" + REVISION + "/x/y/z")
            opener.assert_not_called()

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

    def test_approved_status_with_unresolved_rights_refuses_before_fetch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.csv"
            row = review_row()
            row["rights_review_notes"] = "Approved; exact chapter license is still conditional."
            write_queue(queue, [row])
            calls = []
            with self.assertRaisesRegex(ValueError, "unresolved rights"):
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
