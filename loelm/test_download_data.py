import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from download_data import collect_sources, read_manifest, validate_row, download_text

COLUMNS = [
    "dataset_name", "source_url", "language_code", "source_encoding", "license",
    "attribution_required", "permitted_use", "date_acquired", "file_name", "content_sha256", "notes",
]


class DownloadDataTests(unittest.TestCase):
    def make_row(self, **overrides):
        row = {
            "dataset_name": "Test text", "source_url": "https://example.org/sample.txt",
            "language_code": "en", "source_encoding": "utf-8", "license": "Public domain",
            "attribution_required": "yes", "permitted_use": "commercial",
            "date_acquired": "2026-12-19", "file_name": "sample.txt", "notes": "Test fixture",
        }
        row.update(overrides)
        return row

    def write_manifest(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    def test_accepts_english_and_french(self):
        self.assertEqual(validate_row(self.make_row(), 2)["language_code"], "en")
        self.assertEqual(validate_row(self.make_row(language_code="fr"), 2)["language_code"], "fr")

    def test_rejects_noncommercial_or_unknown_use(self):
        for use in ("non-commercial", "unknown"):
            with self.assertRaises(ValueError):
                validate_row(self.make_row(permitted_use=use), 2)

    def test_rejects_non_https_unsafe_filename_and_unknown_encoding(self):
        for changes in (
            {"source_url": "http://example.org/a.txt"},
            {"file_name": "../sample.txt"},
            {"source_encoding": "auto-detect"},
        ):
            with self.assertRaises(ValueError):
                validate_row(self.make_row(**changes), 2)

    def test_download_converts_latin1_to_utf8_and_enforces_size(self):
        with patch("download_data.urllib.request.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.headers.get.return_value = "text/plain"
            response.read.return_value = "Résumé".encode("iso-8859-1")
            result = download_text("https://example.org/a.txt", 30, "iso-8859-1")
            self.assertEqual(result.decode("utf-8"), "Résumé")
            response.read.return_value = b"x" * 32
            with self.assertRaises(ValueError):
                download_text("https://example.org/a.txt", 30)

    def test_collects_sources_into_language_folders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, output = root / "sources.csv", root / "data"
            self.write_manifest(manifest, [
                self.make_row(),
                self.make_row(dataset_name="French text", language_code="fr",
                              source_encoding="iso-8859-1", file_name="fr_sample.txt"),
            ])
            with patch("download_data.download_text", return_value=b"Sample text."):
                report = collect_sources(manifest, output, 100, 1000)
            self.assertEqual(report["files_downloaded"], 2)
            self.assertTrue((output / "en" / "sample.txt").exists())
            self.assertTrue((output / "fr" / "fr_sample.txt").exists())
            self.assertEqual(report["bytes_by_language"]["en"], 12)
            self.assertEqual(report["bytes_by_language"]["fr"], 12)


    def test_language_filter_downloads_only_requested_language(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, output = root / "sources.csv", root / "data"
            self.write_manifest(manifest, [
                self.make_row(),
                self.make_row(dataset_name="French text", language_code="fr",
                              source_encoding="iso-8859-1", file_name="fr_sample.txt"),
            ])
            with patch("download_data.download_text", return_value=b"English only.") as download:
                report = collect_sources(manifest, output, 100, 1000, language="en")
            self.assertEqual(report["files_downloaded"], 1)
            self.assertTrue((output / "en" / "sample.txt").exists())
            self.assertFalse((output / "fr" / "fr_sample.txt").exists())
            download.assert_called_once()

    def test_verifies_expected_content_sha256_before_saving(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, output = root / "sources.csv", root / "data"
            expected = b"Reviewed content."
            self.write_manifest(manifest, [self.make_row(
                content_sha256=hashlib.sha256(expected).hexdigest(),
            )])
            with patch("download_data.download_text", return_value=expected):
                report = collect_sources(manifest, output, 100, 1000)
            self.assertEqual(report["files_downloaded"], 1)
            self.assertEqual(report["files"][0]["sha256"], hashlib.sha256(expected).hexdigest())

            mismatch_output = root / "mismatch"
            with patch("download_data.download_text", return_value=b"Changed content."):
                mismatch = collect_sources(manifest, mismatch_output, 100, 1000)
            self.assertEqual(mismatch["files_downloaded"], 0)
            self.assertIn("SHA-256 mismatch", mismatch["failures"][0]["error"])
            self.assertFalse((mismatch_output / "en" / "sample.txt").exists())

    def test_rejects_duplicate_output_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "sources.csv"
            self.write_manifest(manifest, [self.make_row(), self.make_row(dataset_name="Second source")])
            with self.assertRaises(ValueError):
                read_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
