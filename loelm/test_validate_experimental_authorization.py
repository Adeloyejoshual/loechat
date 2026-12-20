import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import validate_experimental_authorization as validator

EXPECTED_PINNED_BYTE_SIZE = validator.PINNED_BYTE_SIZE
EXPECTED_PINNED_SHA256 = validator.PINNED_SHA256
EXPECTED_PINNED_REVISION = validator.PINNED_SOURCE_REVISION


class ExperimentalAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "basic_english_extension.txt"
        self.data.write_text("Exact pinned educational text.\n", encoding="utf-8")
        patcher = patch.multiple(
            validator,
            PINNED_SHA256=hashlib.sha256(self.data.read_bytes()).hexdigest(),
            PINNED_BYTE_SIZE=self.data.stat().st_size,
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.record = {
            "schema_version": 1,
            "project": "LoeLM v2",
            "purpose": "Experimental English-language training and testing only",
            "document": {
                "document_id": validator.PINNED_DOCUMENT_ID,
                "source_url": validator.PINNED_SOURCE_URL,
                "source_revision": validator.PINNED_SOURCE_REVISION,
                "sha256": hashlib.sha256(self.data.read_bytes()).hexdigest(),
                "size_bytes": self.data.stat().st_size,
                "language": "en",
            },
            "experimental_authorization": {
                "authorized": True,
                "authorization_date": "2026-12-19",
                "scope": "Experimental English-language training and testing only",
            },
            "rights_review_status": "unresolved",
            "license": "not established",
            "permitted_use": (
                "not established; experimental authorization is recorded separately "
                "and is not a legal rights determination"
            ),
            "production_approval": False,
            "deployment_authorized": False,
        }
        self.record_path = self.root / "authorization.json"
        self._write_record(self.record)

    def tearDown(self):
        self.temp.cleanup()

    def _write_record(self, record):
        self.record_path.write_text(json.dumps(record), encoding="utf-8")

    def test_accepts_exact_pinned_document_for_experiment_only(self):
        report = validator.validate_experimental_authorization(self.record_path, self.data)
        self.assertEqual(report["data_sha256"], self.record["document"]["sha256"])
        self.assertEqual(report["rights_review_status"], "unresolved")
        self.assertFalse(report["production_approval"])
        self.assertFalse(report["deployment_authorized"])
        self.assertFalse(report["legal_clearance_assessed"])

    def test_allowlist_is_locked_to_expected_github_pin(self):
        self.assertEqual(EXPECTED_PINNED_BYTE_SIZE, 7292)
        self.assertEqual(
            EXPECTED_PINNED_SHA256,
            "02e5bfe2c28a08a5805436258bdca4eb51c21f132b031fc601a17a196c65d377",
        )
        self.assertEqual(
            EXPECTED_PINNED_REVISION,
            "3ce71eadd56dc08f15743efdce06142d396dafcc",
        )

    def test_rejects_altered_document_pin_metadata(self):
        for key, value, expected in (
            ("document_id", "other-document", "pinned document ID"),
            ("source_url", "https://example.org/other.txt", "pinned GitHub source URL"),
            ("source_revision", "f" * 40, "fixed pinned source revision"),
            ("sha256", "f" * 64, "fixed pinned document SHA-256"),
        ):
            with self.subTest(key=key):
                record = copy.deepcopy(self.record)
                record["document"][key] = value
                self._write_record(record)
                with self.assertRaisesRegex(ValueError, expected):
                    validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_changed_input_bytes(self):
        self.data.write_bytes(b"x" * self.data.stat().st_size)
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_wrong_document_size(self):
        self.data.write_text("Shortened.", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exactly .* bytes"):
            validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_missing_explicit_authorization(self):
        record = copy.deepcopy(self.record)
        record["experimental_authorization"]["authorized"] = False
        self._write_record(record)
        with self.assertRaisesRegex(ValueError, "No explicit experimental training authorization"):
            validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_any_production_or_deployment_approval(self):
        for key in ("production_approval", "deployment_authorized"):
            with self.subTest(key=key):
                record = copy.deepcopy(self.record)
                record[key] = True
                self._write_record(record)
                with self.assertRaisesRegex(ValueError, "must remain explicitly false"):
                    validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_claimed_rights_clearance(self):
        record = copy.deepcopy(self.record)
        record["rights_review_status"] = "approved"
        self._write_record(record)
        with self.assertRaisesRegex(ValueError, "must not alter unresolved rights-review status"):
            validator.validate_experimental_authorization(self.record_path, self.data)

    def test_rejects_manifest_or_checkpoint_as_data_input(self):
        for suffix in (".csv", ".json", ".pt"):
            path = self.root / f"source{suffix}"
            path.write_text("not a text corpus", encoding="utf-8")
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "pinned .txt document"):
                validator.validate_experimental_authorization(self.record_path, path)


if __name__ == "__main__":
    unittest.main()
