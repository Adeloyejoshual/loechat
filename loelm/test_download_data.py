import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from download_data import collect_sources, read_manifest, validate_row, download_text


COLUMNS = [
    "dataset_name", "source_url", "language_code", "license",
    "attribution_required", "permitted_use", "date_acquired",
    "file_name", "notes",
]


class DownloadDataTests(unittest.TestCase):
    def make_row(self, **overrides):
        row = {
            "dataset_name": "Test text",
            "source_url": "https://example.org/sample.txt",
            "language_code": "en",
            "license": "CC0-1.0",
            "attribution_required": "no",
            "permitted_use": "commercial",
            "date_acquired": "2026-12-19",
            "file_name": "sample.txt",
            "notes": "Test fixture",
        }
        row.update(overrides)
        return row

    def write_manifest(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    def test_accepts_reviewed_english_and_french_sources(self):
        self.assertEqual(validate_row(self.make_row(), 2)["language_code"], "en")
        self.assertEqual(validate_row(self.make_row(language_code="fr"), 2)["language_code"], "fr")

    def test_rejects_noncommercial_or_unknown_use(self):
        with self.assertRaises(ValueError):
            validate_row(self.make_row(permitted_use="non-commercial"), 2)
        with self.assertRaises(ValueError):
            validate_row(self.make_row(permitted_use="unknown"), 2)

    def test_rejects_non_https_and_unsafe_filename(self):
        with self.assertRaises(ValueError):
            validate_row(self.make_row(source_url="http://example.org/a.txt"), 2)
        with self.assertRaises(ValueError):
            validate_row(self.make_row(file_name="../sample.txt"), 2)

    def test_download_validates_utf8_and_size(self):
        with patch("download_data.urllib.request.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.headers.get.return_value = "text/plain"
            response.read.return_value = "Bonjour".encode("utf-8")
            self.assertEqual(download_text("https://example.org/a.txt", 20), b"Bonjour")
            response.read.return_value = b"x" * 22
            with self.assertRaises(ValueError):
                download_text("https://example.org/a.txt", 20)

    def test_collects_sources_into_language_folders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "sources.csv"
            output = root / "data"
            self.write_manifest(manifest, [
                self.make_row(),
                self.make_row(dataset_name="French text", language_code="fr", file_name="fr_sample.txt"),
            ])
            with patch("download_data.download_text", return_value=b"Sample text."):
                report = collect_sources(manifest, output, 100, 1000)
            self.assertEqual(report["files_downloaded"], 2)
            self.assertTrue((output / "en" / "sample.txt").exists())
            self.assertTrue((output / "fr" / "fr_sample.txt").exists())
            self.assertEqual(report["bytes_by_language"]["en"], 12)
            self.assertEqual(report["bytes_by_language"]["fr"], 12)

    def test_rejects_duplicate_output_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "sources.csv"
            self.write_manifest(manifest, [
                self.make_row(),
                self.make_row(dataset_name="Second source"),
            ])
            with self.assertRaises(ValueError):
                read_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
