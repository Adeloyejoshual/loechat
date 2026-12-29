"""Checkpoint & Colab regressions. All payloads and Git fixtures are temporary."""
import ast
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model import LoeLM, LoeLMConfig
from tokenizer import LoeLMTokenizer
from v1 import checkpoint_io
from v1.config import LOELM_V1_NAME
from v1.finetune_v1 import finetune_v1
from v1.train_v1 import atomic_torch_save


class CheckpointFollowupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'source.pt'
        rows = self.root / 'fixture.jsonl'
        rows.write_text('{"prompt":"Hello","response":"Hi"}\n')
        self.args = dict(train_jsonl=rows, val_jsonl=rows, checkpoint_dir=self.root / 'out',
                         device_name='cpu', max_steps=0)
        model = LoeLM(LoeLMConfig(embedding_dimension=8, attention_heads=1, transformer_layers=1))
        self.payload = dict(model_type='LoeLM', model_name=LOELM_V1_NAME, stage='sft',
                            config=vars(model.config), model_state_dict=model.state_dict(),
                            tokenizer_config=LoeLMTokenizer().checkpoint_config(), step=0,
                            best_val_loss=float('inf'), last_train_loss=1.,
                            optimizer_state_dict=torch.optim.AdamW(model.parameters()).state_dict(),
                            rng_state_python=random.getstate(), rng_state_torch=torch.get_rng_state(),
                            rng_state_cuda=None, scaler_state_dict=None)

    def test_drive_base_and_resume_require_pin_and_verify_before_load(self):
        torch.save(self.payload, self.path)
        pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with patch.object(checkpoint_io, 'COLAB_DRIVE_ROOT', self.root):
            for path_key, pin_key in [('base_checkpoint', 'expected_base_sha256'),
                                      ('resume_path', 'expected_resume_sha256')]:
                args = {path_key: self.path, **self.args}
                for bad in (None, '', 'G' * 64, 'f' * 63, '0' * 64):
                    with self.subTest(path_key=path_key, bad=bad), patch.object(torch, 'load') as load:
                        with self.assertRaisesRegex(ValueError, 'SHA-256'):
                            finetune_v1(**args, **{pin_key: bad})
                        load.assert_not_called()
                result = finetune_v1(**args, **{pin_key: pin})
                self.assertEqual(result['last_train_loss'], 1. if path_key == 'resume_path' else 0.)

    def test_base_pin_never_silently_ignored_on_resume(self):
        with self.assertRaisesRegex(ValueError, 'expected-base-sha256'):
            finetune_v1(**self.args, resume_path=self.path, expected_base_sha256='a' * 64)

    def test_missing_resume_fields_fail_closed(self):
        for field in self.payload:
            with self.subTest(field=field):
                torch.save({k: v for k, v in self.payload.items() if k != field}, self.path)
                with self.assertRaisesRegex(ValueError, field):
                    finetune_v1(**self.args, resume_path=self.path)
        self.assertFalse(self.args['checkpoint_dir'].exists())

    def test_incompatible_resume_state(self):
        for key, value, message in [('stage', 'pretrain', 'SFT checkpoint'), ('step', True, 'step'),
                                    ('config', {}, 'config'), ('tokenizer_config', {}, 'tokenizer'),
                                    ('optimizer_state_dict', {}, 'optimizer_state_dict'),
                                    ('scaler_state_dict', {}, 'precision'), ('rng_state_python', None, 'RNG'),
                                    ('rng_state_torch', torch.ones(1), 'RNG'), ('rng_state_cuda', [], 'CUDA')]:
            with self.subTest(key=key):
                torch.save({**self.payload, key: value}, self.path)
                with self.assertRaisesRegex(ValueError, message):
                    finetune_v1(**self.args, resume_path=self.path)

    def test_checkpoint_without_training_state_is_base_only(self):
        base = {k: self.payload[k] for k in ('model_type', 'model_state_dict', 'config', 'tokenizer_config')}
        torch.save(base, self.path)
        self.assertEqual(finetune_v1(**self.args, base_checkpoint=self.path)['start_step'], 0)
        with self.assertRaisesRegex(ValueError, 'missing fields'):
            finetune_v1(**self.args, resume_path=self.path)

    def test_nonzero_step_with_missing_adam_moments_is_not_exact_resume(self):
        torch.save({**self.payload, 'step': 1}, self.path)
        with self.assertRaisesRegex(ValueError, 'missing AdamW parameter state'):
            finetune_v1(**{**self.args, 'max_steps': 1}, resume_path=self.path)

    def test_save_then_replace_uses_distinct_private_temporary_files(self):
        names = []
        original = os.replace
        def replace(src, dst):
            self.assertEqual(src.parent, dst.parent)
            self.assertEqual(src.stat().st_mode & 0o077, 0)
            names.append(src)
            original(src, dst)
        with patch('v1.train_v1.os.replace', side_effect=replace):
            for step in (1, 2):
                atomic_torch_save({'step': step}, self.path)
                self.assertEqual(checkpoint_io.load_training_checkpoint(self.path), {'step': step})
        self.assertNotEqual(*names)
        self.assertFalse(any(p.exists() for p in names))

    def test_failed_and_interrupted_saves_preserve_previous_file(self):
        self.path.write_bytes(b'previous contents')
        before = set(self.root.iterdir())
        for error in (OSError('write failed'), KeyboardInterrupt()):
            def fail(payload, stream):
                stream.write(b'partial')
                raise error
            with patch.object(torch, 'save', side_effect=fail), self.assertRaises(type(error)):
                atomic_torch_save({}, self.path)
            self.assertEqual(before, set(self.root.iterdir()))
            self.assertEqual(self.path.read_bytes(), b'previous contents')
        with patch('v1.train_v1.os.replace', side_effect=OSError), self.assertRaises(OSError):
            atomic_torch_save({}, self.path)
        self.assertEqual(before, set(self.root.iterdir()))
        self.assertEqual(self.path.read_bytes(), b'previous contents')


class ColabTrustTests(unittest.TestCase):
    def setUp(self):
        cells = json.loads((ROOT / 'v1/LoeLM_V1_Colab.ipynb').read_text())['cells']
        self.src = [''.join(c['source']) for c in cells]
        self.ns = dict(re=re, Path=Path, subprocess=subprocess, sys=sys)
        # Exercise actual notebook functions without cloning or mounting Drive.
        for node in ast.parse(self.src[2]).body:
            if isinstance(node, ast.FunctionDef):
                exec(compile(ast.Module(body=[node], type_ignores=[]), '<cell2>', 'exec'), self.ns)

    def test_checkout_must_be_clean_and_at_reviewed_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()
            git('init', '-q'); git('-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
                                   'commit', '--allow-empty', '-qm', 'fixture')
            self.ns.update(repo=repo, reviewed=git('rev-parse', 'HEAD'))
            self.ns['verify_checkout']()
            (repo/'unexpected.py').touch()
            with self.assertRaises(RuntimeError): self.ns['verify_checkout']()
            (repo/'unexpected.py').unlink(); self.ns['reviewed'] = '0' * 40
            with self.assertRaises(RuntimeError): self.ns['verify_checkout']()

    def test_notebook_requires_explicit_mode_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.ns['DRIVE_DIR'] = tmp
            for cell, mode, flag in [(6, 'resume', '--expected-resume-sha256'),
                                     (8, 'resume', '--expected-resume-sha256'),
                                     (8, 'fresh', '--expected-base-sha256')]:
                for answers in [('',), (mode, ''), (mode, 'not-a-pin')]:
                    with patch('builtins.input', side_effect=answers), self.assertRaises(ValueError):
                        exec(self.src[cell], self.ns)
                with patch('builtins.input', side_effect=[mode, 'a' * 64]):
                    exec(self.src[cell], self.ns)
                self.assertEqual(self.ns['pt_args' if cell == 6 else 'sft_args'][-2:], [flag, 'a'*64])
