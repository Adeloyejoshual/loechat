"""Local unit tests for loelm/v1/acquire_fineweb_edu_shard.py (no network / no Drive)."""
from __future__ import annotations

import csv
import hashlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from v1.acquire_fineweb_edu_shard import (
    REPO_ROOT,
    acquire_shard,
    download_atomic,
    ensure_outside_repo,
)


from v1.test_fineweb_review import reviewed_fixture, write_register_for_rows
from v1.prepare_dataset_v1 import build_dataset, assign_split


class _FakeParquetFile:
    def __init__(self, data, batch_limit=None):
        self.schema_arrow = types.SimpleNamespace(names=list(data))
        self.data = data
        self.batch_limit = batch_limit

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_batches(self, *, batch_size, columns):
        for start in range(0, len(next(iter(self.data.values()))), batch_size):
            if self.batch_limit is not None and start >= self.batch_limit:
                raise AssertionError("requested a batch beyond row cap")
            rows = [dict(zip(columns, vals)) for vals in zip(*(self.data[k][start:start+batch_size] for k in columns))]
            yield types.SimpleNamespace(num_rows=len(rows), to_pylist=lambda: rows)


def _fake_pq(data, batch_limit=None):
    return types.SimpleNamespace(ParquetFile=lambda path: _FakeParquetFile(data, batch_limit))


class TestAcquireFineWebEduShard(unittest.TestCase):
    def test_rejects_drive_dir_inside_repo(self) -> None:
        with self.assertRaises(ValueError):
            ensure_outside_repo(REPO_ROOT / "loelm" / "data")

    def test_hash_mismatch_fails_before_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw_payloads"
            raw.mkdir()
            (raw / "000_00000.parquet").write_bytes(b"corrupt-bytes")
            with self.assertRaises(RuntimeError) as ctx:
                acquire_shard(root, allow_temp_for_tests=True, pq_module=_fake_pq({"text": []}))
            self.assertIn("SHA-256 mismatch", str(ctx.exception))

    def test_interrupted_download_cleans_part_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "000_00000.parquet"
            def _boom(url, target):
                Path(target).write_bytes(b"partial")
                raise ConnectionError("simulated disconnect")
            with mock.patch("urllib.request.urlretrieve", side_effect=_boom):
                with self.assertRaises(ConnectionError):
                    download_atomic("https://example.org/file.parquet", dest)
            self.assertFalse(dest.exists())
            self.assertFalse(dest.with_suffix(".parquet.part").exists())

    def test_malformed_parquet_missing_text_column_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw_payloads"
            raw.mkdir()
            pq_file = raw / "000_00000.parquet"
            pq_file.write_bytes(b"fake-parquet")
            sha = hashlib.sha256(pq_file.read_bytes()).hexdigest()
            with self.assertRaises(ValueError) as ctx:
                acquire_shard(
                    root,
                    expected_sha256=sha,
                    allow_temp_for_tests=True,
                    pq_module=_fake_pq({"wrong_col": ["abc"]}),
                )
            self.assertIn("missing required 'text' column", str(ctx.exception))

    def test_empty_docs_partial_test_naming_and_existing_file_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw_payloads"
            raw.mkdir()
            pq_file = raw / "000_00000.parquet"
            pq_file.write_bytes(b"valid-fake-parquet")
            sha = hashlib.sha256(pq_file.read_bytes()).hexdigest()
            fake_data = {
                "text": [
                    "",
                    None,
                    "This is a clean, valid English document with more than enough words and characters to pass quality filtering.",
                ],
                "language": ["en", "en", "en"],
            }
            report = acquire_shard(
                root,
                max_docs=2,
                expected_sha256=sha,
                allow_temp_for_tests=True,
                pq_module=_fake_pq(fake_data, batch_limit=2),
            )
            self.assertTrue(report["is_partial_test"])
            self.assertEqual(report["rights_review_status"], "pending_local_extraction")
            self.assertEqual(report["total_documents_read"], 2)
            self.assertEqual(report["kept_documents"], 0)
            self.assertEqual(report["rejected_reasons"].get("empty_or_non_string_text"), 2)
            self.assertIn("sample_2.utf8pack", report["payload_path"])

            # Existing-file protection refuses overwrite without explicit flag.
            with self.assertRaises(FileExistsError):
                acquire_shard(
                    root,
                    max_docs=2,
                    expected_sha256=sha,
                    allow_temp_for_tests=True,
                    pq_module=_fake_pq(fake_data, batch_limit=2),
                )

    def test_document_ranges_review_and_split_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw_payloads"
            raw.mkdir()
            data = b"fixture"
            (raw / "000_00000.parquet").write_bytes(data)
            # Two distinct paragraphs per document, including multibyte UTF-8.
            texts = ["\n\n".join(f"Article {n} section {i} explains how cafés roast coffee beans and how "
                                  "local customers judge the flavor of freshly ground coffee." for i in (1, 2))
                     for n in range(180)]
            report = acquire_shard(root, expected_sha256=hashlib.sha256(data).hexdigest(),
                                   pq_module=_fake_pq({"text": texts, "language": ["en"] * len(texts),
                                                       "url": [f"https://example.org/{n}" for n in range(len(texts))]}))
            manifest = Path(report["document_manifest_path"])
            with manifest.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), len(texts))
            self.assertEqual(len({r["document_id"] for r in rows}), len(texts))
            args = dict(payload_dir=raw, output_dir=root/"prepared",
                        permission_register_path=write_register_for_rows(root/"permission_register.csv", rows))
            pending = build_dataset(manifest_path=manifest, **args)
            self.assertEqual(pending["rejected_reasons"]["rights_not_approved:pending_local_extraction"], len(texts))
            # Explicitly reviewed *synthetic* copy; original manifest stays pending.
            reviewed = root / "fixture-reviewed.csv"
            reviewed_rows = [reviewed_fixture(row) for row in rows]
            reviewed_rows += [reviewed_fixture({**rows[0], **change})
                              for change in (dict(byte_length="-1"), dict(document_id=""), dict(content_sha256="0" * 64))]
            with reviewed.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=rows[0]); w.writeheader()
                for n, row in enumerate(rows):
                    self.assertEqual(row["source_url"], f"https://example.org/{n}")
                    self.assertEqual(row["parquet_row"], str(n))
                for reviewed_row in reviewed_rows:
                    w.writerow(reviewed_row)
            args["permission_register_path"] = write_register_for_rows(root/"permission_register.csv", reviewed_rows)
            result = build_dataset(manifest_path=reviewed, **args)
            self.assertEqual(result["rejected_reasons"], {"invalid_document_range": 1, "missing_document_id": 1, "sha256_mismatch": 1})
            splits = {s: set(Path(stat["path"]).read_text().strip().split("\n\n")) for s,stat in result["splits"].items()}
            for stat in result["splits"].values():
                self.assertGreater(stat["source_documents"], 0)
            for row, text in zip(rows, texts):
                for paragraph in text.split("\n\n"):
                    self.assertEqual([s for s, blocks in splits.items() if paragraph in blocks], [assign_split(row["document_id"])])

    def test_real_parquet_pilot_matches_full_prefix(self):
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("optional acquisition dependency pyarrow not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw_payloads"
            raw.mkdir()
            path = raw / "000_00000.parquet"
            texts = [f"Page {i} describes how river valleys change shape during winter floods and how towns build bridges above the water." for i in range(200)]
            texts[0] = ""
            pq.write_table(pa.table({"text": texts, "id": [f"page-{i}" for i in range(200)]}), path, row_group_size=17)
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            def read(cap):
                report = acquire_shard(root, expected_sha256=sha, max_docs=cap)
                with Path(report["document_manifest_path"]).open() as f:
                    return list(csv.DictReader(f))
            sample, full = read(130), read(None)
            self.assertEqual(len(sample), 129)
            self.assertEqual(len(full), 199)
            self.assertEqual([r['document_id'] for r in sample], [r['document_id'] for r in full[:129]])
            self.assertEqual(sample[0]['document_id'], 'fineweb-edu:id:page-1')
            self.assertEqual(sample[0]['language_code'], 'missing_column')

    def test_invalid_row_cap_does_not_download(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("urllib.request.urlretrieve") as dl:
            with self.assertRaisesRegex(ValueError, "positive"):
                acquire_shard(Path(tmp), max_docs=0)
            dl.assert_not_called()


if __name__ == "__main__":
    unittest.main()
