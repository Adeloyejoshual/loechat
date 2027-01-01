"""Fail-closed checks at the production V1 tokenizer and pretraining boundary."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from v1 import train_tokenizer_v1 as fitting
from v1.prepared_inputs import POLICY, verified_splits


class PreparedInputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'train.txt'
        self.data = b'private synthetic corpus'
        self.path.write_bytes(self.data)
        self.report = dict(schema_version=4, manifest_sha256='b'*64, permission_register_sha256='c'*64,
                           pipeline='LoeLM-V1-dataset', rights_policy=POLICY,
                           leakage_check='passed', splits={'train': dict(bytes=len(self.data),
                           sha256=hashlib.sha256(self.data).hexdigest())})
        self.rpath = self.root / 'dataset_report.json'
        self.pin = self.publish_fixture()

    def publish_fixture(self):
        raw = json.dumps(self.report).encode()
        self.rpath.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_missing_wrong_and_stale_report_pins(self):
        for pin in (None, '', 'g'*64, '0'*64):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                verified_splits({'train': self.path}, pin)
        self.rpath.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing preparation report'):
            verified_splits({'train': self.path}, self.pin)
        self.report['schema_version'] = 1
        new_pin = self.publish_fixture()
        for pin in (self.pin, new_pin):
            with self.assertRaises(ValueError):
                verified_splits({'train': self.path}, pin)

    def test_legacy_or_unbound_report_is_rejected_even_with_its_correct_pin(self):
        for schema, manifest_digest in ((2, 'b'*64), (3, 'b'*64), (3, None), (3, 'not-a-hash')):
            with self.subTest(schema=schema, digest=manifest_digest):
                self.report['schema_version'] = schema
                self.report['manifest_sha256'] = manifest_digest
                with self.assertRaisesRegex(ValueError, 'Not a verified'):
                    verified_splits({'train': self.path}, self.publish_fixture())

    def test_report_without_permission_register_binding_is_rejected(self):
        for register_digest in (None, 'not-a-hash', '0'*63):
            with self.subTest(digest=register_digest):
                self.report['permission_register_sha256'] = register_digest
                with self.assertRaisesRegex(ValueError, 'Not a verified'):
                    verified_splits({'train': self.path}, self.publish_fixture())

    def test_split_content_and_roles_are_bound(self):
        with self.assertRaises(ValueError):
            verified_splits({'validation': self.path}, self.pin)
        self.path.write_bytes(self.data.upper())
        with self.assertRaisesRegex(ValueError, 'mismatched train'):
            verified_splits({'train': self.path}, self.pin)

    def test_tokenizer_fits_only_verified_snapshot(self):
        args = ['fit', '--train-text', str(self.path), '--output', str(self.root/'tokenizer.json'),
                '--expected-report-sha256', self.pin]
        def probe(snapshot, *a, **kw):
            self.path.write_bytes(b'other bytes')
            self.assertEqual(Path(snapshot).read_bytes(), self.data)
            raise StopIteration
        with patch.object(sys, 'argv', args), patch.object(fitting, 'train_bpe_tokenizer', side_effect=probe):
            with self.assertRaises(StopIteration): fitting.main()
        for candidate in (self.path, self.root/'raw.utf8pack'):
            candidate.write_bytes(b'other bytes')
            args[2] = str(candidate)
            with patch.object(sys, 'argv', args), patch.object(fitting, 'train_bpe_tokenizer') as fit:
                with self.assertRaises(ValueError): fitting.main()
                fit.assert_not_called()
