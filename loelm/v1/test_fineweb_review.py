"""Independent acquisition contract tests: no network, Drive or training job."""
import csv
import json
import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from v1 import acquire_fineweb_edu_shard as acq
from v1.prepare_dataset_v1 import assign_split, build_dataset

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
except ImportError:
    pa = pq = None


def reviewed_fixture(row):
    """Synthetic first-party review register, keyed by the fixture page digest."""
    evidence = dict(review_ref='review:fixtures/' + row['content_sha256'],
                    document_id=row['document_id'], content_sha256=row['content_sha256'])
    return dict(row, rights_review_status='approved', page_rights_review_status='approved',
                page_rights_evidence=json.dumps(evidence))


REGISTER_FIELDS = ('review_ref', 'dataset_name', 'source_url', 'source_revision', 'file_name',
                   'document_id', 'content_sha256', 'licence_basis', 'evidence_location',
                   'human_verification_status', 'reviewed_by', 'reviewed_on')


def write_register_for_rows(path, records):
    """Write a synthetic permission register mirroring the given manifest rows.

    Rows that cannot form a valid register entry (blank identity fields) are
    omitted; the builder rejects those rows before the register check.
    """
    seen = set()
    with Path(path).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=REGISTER_FIELDS)
        writer.writeheader()
        for row in records:
            doc_id = (row.get('document_id') or '').strip()
            sha = (row.get('content_sha256') or '').strip().lower()
            if (not doc_id or doc_id in seen or not re.fullmatch(r'[a-f0-9]{64}', sha or '')
                    or not (row.get('source_url') or '').strip()
                    or not (row.get('source_revision') or '').strip()):
                continue
            seen.add(doc_id)
            try:
                ref = json.loads(row.get('page_rights_evidence') or '').get('review_ref')
            except (ValueError, AttributeError):
                ref = None
            if not isinstance(ref, str) or not re.fullmatch(
                    r'review:[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*', ref):
                ref = None
            approved = (row.get('rights_review_status') == 'approved'
                        and row.get('page_rights_review_status') in ('approved', None))
            writer.writerow(dict(
                review_ref=ref or f'review:fixtures/{sha}',
                dataset_name=row.get('dataset_name') or 'fixture',
                source_url=row['source_url'],
                source_revision=row['source_revision'],
                file_name=row.get('file_name') or 'fixture.utf8pack',
                document_id=doc_id,
                content_sha256=sha,
                licence_basis=row.get('dataset_license') or 'Fixture licence basis recorded by the reviewer',
                evidence_location='loelm/v1/test_fineweb_review.py',
                human_verification_status='approved' if approved else 'pending',
                reviewed_by='Fixture Reviewer',
                reviewed_on='2026-01-15'))
    return Path(path)


def paragraph(key):
    return f"Observation {key}: café staff in the old village measure the temperature of fresh coffee and record how long it takes to cool."


def rows(path):
    with Path(path).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def write_rows(path, records):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=acq.MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(records)


@unittest.skipUnless(pq, 'requires optional pyarrow')
class FineWebReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = self.root / 'raw_payloads'
        self.raw.mkdir()
        self.archive = self.raw / '000_00000.parquet'
        self.manifest = self.root / 'fixture-review.csv'

    def shard(self, path, texts, ids):
        table = pa.table({'text': texts, 'id': ids, 'language': ['en'] * len(ids),
                          'url': [f'https://example.org/{i}' for i in range(len(ids))]})
        pq.write_table(table, path, row_group_size=128)
        return acq.sha256_file(path)

    def prepare(self, records):
        write_rows(self.manifest, records)
        register = write_register_for_rows(self.root / 'permission_register.csv', records)
        return build_dataset(manifest_path=self.manifest, payload_dir=self.raw,
                             output_dir=self.root / 'splits', permission_register_path=register)

    def test_two_physical_shards_duplicate_and_split_scope(self):
        # The shipped CLI supports one pin. Simulate two independent pin sets at
        # the extractor boundary; combine their manifests for ONE builder run.
        ids = [next(str(i) for i in range(500) if assign_split(f'fineweb-edu:id:{i}') == split)
               for split in ('train', 'validation', 'test')]
        records = []
        for number in range(2):
            path = self.raw / f'{number}.parquet'
            texts = ['\n\n'.join((paragraph(i+'a'), paragraph(i+'b'))) for i in ids]
            if number:
                texts = [text.upper() for text in texts]
            # New IDs on the second archive: dedup must be by content, not just ID.
            sha = self.shard(path, texts, ids if not number else [f"alternate-{i}" for i in ids])
            pack, index = path.with_suffix('.utf8pack'), path.with_suffix('.csv')
            url = 'https://example.org/revision/' + path.name
            with patch.multiple(acq, PINNED_PATH=path.name, PINNED_URL=url, DATASET=f'shard-{number}'):
                acq.extract_from_parquet(path, pack, index, archive_sha=sha, max_docs=None, pq_module=pq)
            for i, row in enumerate(rows(index)):
                self.assertEqual(row['rights_review_status'], 'pending_local_extraction')
                self.assertEqual(row['dataset_license'], 'ODC-By-1.0')
                self.assertEqual((row['source_revision'], row['archive_url'], row['remote_archive_sha256'],
                                  row['parquet_row'], row['source_url']),
                                 (acq.PINNED_REVISION, url, sha, str(i), f'https://example.org/{i}'))
                records.append(row)
        pending = self.prepare(records)
        self.assertTrue(all(s['bytes'] == 0 for s in pending['splits'].values()))
        result = self.prepare([reviewed_fixture(r) for r in records])
        self.assertEqual(result['rejected_reasons'], {'duplicate_document': 6})
        for i in ids:
            split = assign_split(f'fineweb-edu:id:{i}')
            self.assertEqual(Path(result['splits'][split]['path']).read_text().splitlines(),
                             [paragraph(i+'a'), '', paragraph(i+'b')])

    def test_500_row_prefix_ids_hashes_and_ranges(self):
        texts = [paragraph(i) if i % 73 else '' for i in range(1200)]
        sha = self.shard(self.archive, texts, [None if i % 2 else str(i) for i in range(len(texts))])
        sample = acq.acquire_shard(self.root, max_docs=500, expected_sha256=sha)
        full = acq.acquire_shard(self.root, expected_sha256=sha)
        self.assertEqual(sample['total_documents_read'], 500)
        prefix = rows(sample['document_manifest_path'])
        self.assertEqual(len(prefix), sum(bool(t) for t in texts[:500]))
        pack = Path(sample['payload_path']).read_bytes()
        for left, right in zip(prefix, rows(full['document_manifest_path'])):
            for field in ('document_id', 'content_sha256', 'parquet_row', 'byte_offset', 'byte_length'):
                self.assertEqual(left[field], right[field])
            start, length = int(left['byte_offset']), int(left['byte_length'])
            data = pack[start:start+length]
            self.assertEqual(data, texts[int(left['parquet_row'])].encode())
            self.assertEqual(hashlib.sha256(data).hexdigest(), left['content_sha256'])

    def test_pilot_never_materializes_python_rows_beyond_cap(self):
        sha = self.shard(self.archive, [paragraph(i) for i in range(1024)], list(range(1024)))
        sizes = []
        class InstrumentedFile(pq.ParquetFile):
            def iter_batches(self, **kwargs):
                for batch in super().iter_batches(**kwargs):
                    sizes.append(batch.num_rows)
                    yield batch
        # Count materialized Python rows separately from logical rows processed.
        counts = []
        class Batch:
            def __init__(self, batch): self.batch = batch
            def to_pylist(self):
                counts.append(self.batch.num_rows)
                return self.batch.to_pylist()
            def slice(self, *args): return Batch(self.batch.slice(*args))
            def __getattr__(self, key): return getattr(self.batch, key)
        class CountingFile(InstrumentedFile):
            def iter_batches(self, **kwargs):
                for batch in super().iter_batches(**kwargs): yield Batch(batch)
        result = acq.acquire_shard(self.root, max_docs=500, expected_sha256=sha,
                                   pq_module=SimpleNamespace(ParquetFile=CountingFile))
        self.assertEqual(result['total_documents_read'], 500)
        self.assertLessEqual(max(sizes), 128)
        self.assertLess(sum(sizes), 1024)
        self.assertLessEqual(sum(counts), 500)

    def test_reviewed_pack_requires_licence_and_archive_provenance(self):
        sha = self.shard(self.archive, [paragraph(1)], ['one'])
        result = acq.acquire_shard(self.root, expected_sha256=sha)
        record, = rows(result['document_manifest_path'])
        approved = reviewed_fixture(record)
        for field in ('dataset_license', 'source_revision', 'archive_url', 'remote_archive_sha256',
                      'parquet_row', 'source_url', 'page_rights_evidence', 'page_rights_review_status'):
            with self.subTest(field=field):
                stats = self.prepare([{**approved, field: ''}])
                self.assertTrue(all(s['bytes'] == 0 for s in stats['splits'].values()))

    def test_pending_raw_pack_rejected_at_pretraining_input_boundary(self):
        from v1.config import LoeLMV1Config
        from v1.train_v1 import train

        sha = self.shard(self.archive, [paragraph(1)], ['one'])
        result = acq.acquire_shard(self.root, expected_sha256=sha)
        self.assertEqual(rows(result['document_manifest_path'])[0]['rights_review_status'],
                         'pending_local_extraction')
        val = self.root / 'val.txt'
        val.write_text(paragraph('validation'))
        cfg = LoeLMV1Config()
        with patch('v1.train_v1.LoeLMBPETokenizer.from_file') as tokenizer:
            tokenizer.return_value.vocab_size = cfg.vocab_size
            # An empty synthetic encoding forces early exit; no model or training step.
            tokenizer.return_value.encode_training_text.return_value = []
            with self.assertRaises(ValueError):
                train(train_text=Path(result['payload_path']), val_text=val,
                      tokenizer_path=self.root/'fixture-tokenizer', checkpoint_dir=self.root/'out',
                      cfg=cfg, device_name='cpu')
            tokenizer.return_value.encode_training_text.assert_not_called()

    def test_interrupted_download_publishes_nothing(self):
        def interrupted(url, path):
            Path(path).write_bytes(b'synthetic partial download')
            raise ConnectionError('test interruption')
        with patch('urllib.request.urlretrieve', side_effect=interrupted), self.assertRaises(ConnectionError):
            acq.acquire_shard(self.root)
        self.assertEqual(list(self.raw.iterdir()), [])

    def test_truncated_download_not_promoted_to_verified_cache(self):
        with patch('urllib.request.urlretrieve', side_effect=lambda url,p: Path(p).write_bytes(b'short')):
            with self.assertRaisesRegex(RuntimeError, 'SHA-256 mismatch'):
                acq.acquire_shard(self.root)
        self.assertEqual(list(self.raw.iterdir()), [], 'Invalid archive left under the final cache name')

    def test_publication_failure_exposes_no_incomplete_generation(self):
        sha = self.shard(self.archive, [paragraph(1)], ['one'])
        replace = os.replace
        def interrupt(src, dest):
            if Path(dest).suffix == '.json': raise OSError('simulated failure committing pointer')
            replace(src, dest)
        with patch.object(acq.os, 'replace', side_effect=interrupt), self.assertRaises(OSError):
            acq.acquire_shard(self.root, expected_sha256=sha)
        self.assertEqual(set(self.raw.iterdir()), {self.archive}, 'Incomplete extraction was published')

    def test_failed_overwrite_keeps_previous_generation_and_can_retry(self):
        sha = self.shard(self.archive, [paragraph(1)], ['one'])
        first = acq.acquire_shard(self.root, expected_sha256=sha)
        pointer, = self.raw.glob('*_acquisition_report.json')
        before = pointer.read_bytes()
        replace = os.replace
        def fail_commit(src, dest):
            if dest == pointer:
                raise OSError('interrupted pointer commit')
            replace(src, dest)
        with patch.object(acq.os, 'replace', side_effect=fail_commit), self.assertRaises(OSError):
            acq.acquire_shard(self.root, expected_sha256=sha, overwrite=True)
        self.assertEqual(pointer.read_bytes(), before)
        second = acq.acquire_shard(self.root, expected_sha256=sha, overwrite=True)
        self.assertNotEqual(first['payload_path'], second['payload_path'])
        for report in (first, second):
            self.assertEqual(acq.sha256_file(Path(report['payload_path'])), report['payload_sha256'])
            self.assertEqual(acq.sha256_file(Path(report['document_manifest_path'])), report['document_manifest_sha256'])

    def test_unverified_cache_is_removed_and_retry_succeeds(self):
        sha = self.shard(self.archive, [paragraph(1)], ['one'])
        valid = self.archive.read_bytes()
        self.archive.write_bytes(b'invalid old cache')
        with self.assertRaisesRegex(RuntimeError, 'SHA-256 mismatch'):
            acq.acquire_shard(self.root, expected_sha256=sha)
        self.assertFalse(self.archive.exists())
        with patch('urllib.request.urlretrieve', side_effect=lambda url, path: Path(path).write_bytes(valid)):
            report = acq.acquire_shard(self.root, expected_sha256=sha)
        self.assertEqual(report['kept_documents'], 1)
        self.assertEqual(acq.sha256_file(self.archive), sha)
