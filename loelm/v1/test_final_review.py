"""Recreated independent PR 44 checks: local fixtures only, including abrupt process exits."""
import ast
import csv
import hashlib
import json
import multiprocessing
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from v1 import acquire_fineweb_edu_shard as acq
from v1.prepare_dataset_v1 import assign_split, build_dataset
from v1.prepared_inputs import verified_splits
from v1.test_fineweb_review import write_register_for_rows


class FixtureFile:
    schema_arrow = SimpleNamespace(names=['text', 'language', 'url'])

    def __init__(self, archive): pass
    def __enter__(self): return self
    def __exit__(self, *args): pass

    def iter_batches(self, **options):
        yield SimpleNamespace(num_rows=1, to_pylist=lambda: [dict(
            text='A botanist recorded the dates when the first leaves appeared on each tree in the village every spring.',
            language='en', url='https://example.org/trees')])


def publish(root, digest):
    return acq.acquire_shard(root, expected_sha256=digest, overwrite=True,
                             pq_module=SimpleNamespace(ParquetFile=FixtureFile))


def stop_publisher(root, digest, point):
    real_replace, real_write = os.replace, Path.write_text

    def replace(src, dst):
        stage = 'pointer' if Path(dst).suffix == '.json' else 'generation'
        if point == 'before-' + stage: os._exit(73)
        real_replace(src, dst)
        if point == 'after-' + stage: os._exit(73)

    def write(path, *args, **kwargs):
        result = real_write(path, *args, **kwargs)
        if point == 'staged-report' and path.name.endswith('acquisition_report.json'):
            os._exit(73)
        return result

    with patch.object(os, 'replace', replace), patch.object(Path, 'write_text', write):
        publish(root, digest)


class FinalReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.raw = self.root / 'raw_payloads'
        self.raw.mkdir()
        archive = self.raw / '000_00000.parquet'
        archive.write_bytes(b'synthetic')
        self.digest = acq.sha256_file(archive)
        self.manifest = self.root / 'reviewed.csv'
        self.out = self.root / 'prepared'

    def fixture(self):
        index = publish(self.root, self.digest)['document_manifest_path']
        with Path(index).open(newline='') as f:
            row, = csv.DictReader(f)
        row['rights_review_status'] = row['page_rights_review_status'] = 'approved'
        row['page_rights_evidence'] = json.dumps(self.evidence(row))
        return row

    def evidence(self, row):
        return dict(review_ref='review:publisher/R-1042', document_id=row['document_id'],
                    content_sha256=row['content_sha256'])

    def prepare(self, row):
        with self.manifest.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=row)
            writer.writeheader(); writer.writerow(row)
        digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        register = write_register_for_rows(self.root / 'permission_register.csv', [row])
        report = build_dataset(manifest_path=self.manifest, payload_dir=self.raw, output_dir=self.out,
                               permission_register_path=register,
                               expected_manifest_sha256=digest)
        self.assertEqual(report['manifest_sha256'], digest)
        return report, acq.sha256_file(self.out / 'dataset_report.json')

    def test_preparation_identity_records_which_rights_manifest_was_used(self):
        row = self.fixture()
        before, first_pin = self.prepare(row)
        row['page_rights_evidence'] = json.dumps(dict(self.evidence(row), review_ref='review:publisher/R-1043'))
        after, second_pin = self.prepare(row)
        self.assertEqual(before['splits'], after['splits'])
        self.assertNotEqual(before['manifest_sha256'], after['manifest_sha256'])
        self.assertNotEqual(first_pin, second_pin)
        with self.assertRaisesRegex(ValueError, 'manifest SHA-256 mismatch'):
            build_dataset(manifest_path=self.manifest, payload_dir=self.raw, output_dir=self.out,
                          permission_register_path=self.root / 'permission_register.csv',
                          expected_manifest_sha256=before['manifest_sha256'])

        # Change the source in place at the parser boundary. The report must
        # still describe the bytes actually passed to the CSV reader.
        reader = csv.DictReader
        def replace_then_parse(stream):
            self.manifest.write_bytes(b'changed after snapshot')
            return reader(stream)
        with patch.object(csv, 'DictReader', side_effect=replace_then_parse):
            stable = build_dataset(manifest_path=self.manifest, payload_dir=self.raw, output_dir=self.out,
                                   permission_register_path=self.root / 'permission_register.csv',
                                   expected_manifest_sha256=after['manifest_sha256'])
        self.assertEqual(stable, after)

    def test_dataset_licence_alone_is_not_page_evidence(self):
        row = self.fixture()
        report, _ = self.prepare(row)
        self.assertEqual(sum(s['documents'] for s in report['splits'].values()), 1)
        e = self.evidence(row)
        for bad in (row['dataset_license'], 'synthetic permission', json.dumps(dict(e, review_ref=row['dataset_license'])),
                    json.dumps(dict(e, document_id='another-page')), json.dumps(dict(e, content_sha256='0'*64))):
            with self.subTest(evidence=bad):
                report, _ = self.prepare(dict(row, page_rights_evidence=bad))
                self.assertEqual(report['rejected_reasons'], {'invalid_page_review_reference': 1})

    def test_notebook_producer_uses_reviewed_launcher(self):
        cells = [''.join(c['source']) for c in json.loads((ROOT/'v1/LoeLM_V1_Colab.ipynb').read_text())['cells']]
        ns = dict(os=os, sys=sys, re=re, Path=Path, DRIVE_DIR=str(self.root), repo=self.root,
                  verify_checkout=Mock(), subprocess=Mock())
        node, = [n for n in ast.parse(cells[2]).body if getattr(n, 'name', '') == 'run_reviewed']
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<launcher>', 'exec'), ns)
        report_pin = 'c'*64
        ns['subprocess'].run.return_value.stdout = f'fixture\nPreparation report SHA-256: {report_pin}\n'
        register = self.root / 'permission_register.csv'
        with patch('builtins.input', side_effect=[str(self.manifest), self.digest,
                                                  str(register), 'e' * 64]), patch('builtins.print'):
            exec(cells[4], ns)
        ns['verify_checkout'].assert_called_once()
        cmd = ns['subprocess'].run.call_args.args[0]
        self.assertIn('loelm/v1/prepare_dataset_v1.py', cmd)
        self.assertEqual(cmd[cmd.index('--manifest')+1], self.manifest)
        self.assertEqual(cmd[cmd.index('--expected-manifest-sha256')+1], self.digest)
        self.assertEqual(cmd[cmd.index('--permission-register')+1], register)
        self.assertEqual(cmd[cmd.index('--expected-permission-register-sha256')+1], 'e' * 64)
        with patch('builtins.input', return_value='d'*64), self.assertRaises(ValueError): exec(cells[5], ns)
        self.assertIsNone(ns['report_pin'])
        with patch('builtins.input', return_value=report_pin): exec(cells[5], ns)
        self.assertEqual(ns['report_pin'], report_pin)
        for i in (5, 6): self.assertIn("'--expected-report-sha256', report_pin", cells[i])

    def test_pin_rejects_joint_replacement_of_split_and_report(self):
        row = self.fixture()
        row['document_id'] = next(str(i) for i in range(100) if assign_split(str(i)) == 'train')
        row['page_rights_evidence'] = json.dumps(self.evidence(row))
        report, pin = self.prepare(row)
        data = self.out / 'train.txt'
        self.assertTrue(verified_splits({'train': data}, pin)['train'])
        data.write_bytes(b'replacement')
        report['splits']['train'].update(bytes=data.stat().st_size, sha256=acq.sha256_file(data))
        (self.out / 'dataset_report.json').write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, 'report SHA-256 mismatch'):
            verified_splits({'train': data}, pin)

    def test_process_exit_across_publication_boundaries(self):
        initial = publish(self.root, self.digest)
        pointer, = self.raw.glob('*_acquisition_report.json')
        for point in ('staged-report', 'before-generation', 'after-generation', 'before-pointer', 'after-pointer'):
            with self.subTest(point=point):
                child = multiprocessing.get_context('spawn').Process(target=stop_publisher,
                                                                     args=(self.root, self.digest, point))
                child.start(); child.join(45)
                if child.is_alive():
                    child.kill(); child.join(); self.fail('fixture publisher timed out')
                self.assertEqual(child.exitcode, 73)
                current = json.loads(pointer.read_bytes())
                self.assertEqual(current['payload_path'] == initial['payload_path'], point != 'after-pointer')
                for r in (initial, current):
                    self.assertEqual(acq.sha256_file(Path(r['payload_path'])), r['payload_sha256'])
                    self.assertEqual(acq.sha256_file(Path(r['document_manifest_path'])), r['document_manifest_sha256'])
                    self.assertEqual(json.loads((Path(r['payload_path']).parent / pointer.name).read_bytes()), r)
        self.assertEqual(publish(self.root, self.digest)['kept_documents'], 1)
