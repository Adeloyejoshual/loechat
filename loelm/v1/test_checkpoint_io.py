"""Checkpoint trust boundary tests; no training or external checkpoints."""
import hashlib
import pickle
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from v1.checkpoint_io import load_training_checkpoint
from v1.config import LoeLMV1Config
from v1.finetune_v1 import finetune_v1
from v1.train_v1 import train


class CheckpointIOTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "resume.pt"
        torch.save({"step": 9}, self.path)

    def test_missing_or_correct_digest_only_uses_restricted_loader(self):
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        for pin in (None, digest, " " + digest.upper() + "\n"):
            with self.subTest(pin=pin), patch.object(torch, "load", wraps=torch.load) as load:
                self.assertEqual(load_training_checkpoint(self.path, pin), {"step": 9})
                load.assert_called_once()
                self.assertIs(load.call_args.kwargs["weights_only"], True)

    def test_bad_pins_never_reach_deserializer(self):
        with patch.object(torch, "load") as load:
            for pin in ("", "a" * 63, "a" * 65, "g" * 64, "0" * 64):
                with self.subTest(pin=pin), self.assertRaises(ValueError):
                    load_training_checkpoint(self.path, pin)
            load.assert_not_called()

    def test_unsupported_object_is_rejected_even_with_correct_digest(self):
        torch.save({"metadata": Path("not-a-v1-state-field")}, self.path)
        pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaises(pickle.UnpicklingError):
            load_training_checkpoint(self.path, pin)

    def test_pinned_bytes_remain_stable_until_load(self):
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        original_load = torch.load

        def change_source_then_load(snapshot, **kwargs):
            self.path.write_bytes(b"changed after verification")
            return original_load(snapshot, **kwargs)

        with patch.object(torch, "load", side_effect=change_source_then_load):
            self.assertEqual(load_training_checkpoint(self.path, digest)["step"], 9)

    def test_sft_rejects_mismatch_before_reading_model_or_tokenizer(self):
        with patch.object(torch, "load") as load, self.assertRaisesRegex(ValueError, "mismatch"):
            finetune_v1(base_checkpoint=self.path, train_jsonl=self.path, val_jsonl=self.path,
                        checkpoint_dir=self.path.parent, resume_path=self.path,
                        expected_resume_sha256="0" * 64, device_name="cpu")
        load.assert_not_called()

    def test_orphan_pin_cannot_be_silently_ignored(self):
        for runner, fields in ((train, dict(train_text=self.path, val_text=self.path,
                                            tokenizer_path=self.path, cfg=LoeLMV1Config())),
                               (finetune_v1, dict(base_checkpoint=self.path, train_jsonl=self.path,
                                                  val_jsonl=self.path))):
            with self.subTest(runner=runner), self.assertRaisesRegex(ValueError, "requires --resume"):
                runner(**fields, checkpoint_dir=self.path.parent, expected_resume_sha256="0" * 64)
