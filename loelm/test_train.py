"""Unit tests for LoeLM's text training pipeline."""

import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import torch

from train import get_batch, split_data, train


class LoeLMTrainingPipelineTests(unittest.TestCase):
    def test_split_data_keeps_training_and_validation_sections(self):
        tokens = torch.arange(2000, dtype=torch.long)
        training, validation = split_data(tokens, sequence_length=64)
        self.assertEqual(training.numel() + validation.numel(), 2000)
        self.assertGreater(training.numel(), validation.numel())
        self.assertTrue(torch.equal(training[-1:], torch.tensor([1799])))
        self.assertTrue(torch.equal(validation[:1], torch.tensor([1800])))

    def test_split_data_rejects_too_small_corpus(self):
        tokens = torch.arange(100, dtype=torch.long)
        with self.assertRaises(ValueError):
            split_data(tokens, sequence_length=64)

    def test_batch_targets_are_shifted_by_one_token(self):
        tokens = torch.arange(100, dtype=torch.long)
        inputs, targets = get_batch(
            tokens,
            batch_size=4,
            sequence_length=8,
            device=torch.device("cpu"),
        )
        self.assertEqual(tuple(inputs.shape), (4, 8))
        self.assertEqual(tuple(targets.shape), (4, 8))
        self.assertTrue(torch.equal(targets[:, :-1], inputs[:, 1:]))

    def test_warm_start_adds_steps_and_records_initial_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "text.txt"
            data.write_text(("A small training corpus. " * 100), encoding="utf-8")
            first_checkpoint = root / "first.pt"
            second_checkpoint = root / "continued.pt"

            def args(output, init_checkpoint=None):
                return Namespace(
                    data=data, output=output, init_checkpoint=init_checkpoint,
                    steps=1, batch_size=2, sequence_length=8,
                    embedding_dimension=16, attention_heads=4, layers=1,
                    learning_rate=3e-4, dropout=0.0, eval_interval=1,
                    eval_batches=1, seed=7, device="cpu",
                )

            train(args(first_checkpoint))
            train(args(second_checkpoint, first_checkpoint))
            saved = torch.load(second_checkpoint, map_location="cpu", weights_only=True)
            self.assertEqual(saved["training_steps"], 2)
            self.assertEqual(saved["steps_this_run"], 1)
            self.assertEqual(saved["initial_checkpoint"], str(first_checkpoint))


if __name__ == "__main__":
    unittest.main()
