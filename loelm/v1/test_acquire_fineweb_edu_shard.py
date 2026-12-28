"""Local unit tests for loelm/v1/acquire_fineweb_edu_shard.py (no network / no Drive)."""
from __future__ import annotations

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


class _FakeScalar:
    def __init__(self, value):
        self._v = value

    def as_py(self):
        return self._v


class _FakeTable:
    def __init__(self, data: dict[str, list]):
        self._data = data
        self.num_rows = len(next(iter(data.values()), []))

    def __getitem__(self, key: str):
        return [_FakeScalar(v) for v in self._data[key]]


class _FakeParquetFile:
    def __init__(self, names: list[str]):
        self.schema_arrow = types.SimpleNamespace(names=names)


def _fake_pq(data: dict[str, list]):
    return types.SimpleNamespace(
        ParquetFile=lambda path: _FakeParquetFile(list(data.keys())),
        read_table=lambda path, columns: _FakeTable({c: data[c] for c in columns}),
    )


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
                pq_module=_fake_pq(fake_data),
            )
            self.assertTrue(report["is_partial_test"])
            self.assertEqual(report["rights_review_status"], "pending_local_extraction")
            self.assertEqual(report["total_documents_read"], 2)
            self.assertEqual(report["kept_documents"], 0)
            self.assertEqual(report["rejected_reasons"].get("empty_or_non_string_text"), 2)
            self.assertIn("sample_2.txt", report["extracted_txt_path"])

            # Existing-file protection refuses overwrite without explicit flag.
            with self.assertRaises(FileExistsError):
                acquire_shard(
                    root,
                    max_docs=2,
                    expected_sha256=sha,
                    allow_temp_for_tests=True,
                    pq_module=_fake_pq(fake_data),
                )


if __name__ == "__main__":
    unittest.main()
