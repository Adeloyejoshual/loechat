"""Unit tests for LoeLM's text training pipeline."""

import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import torch

from train import get_batch, split_data, train
from bpe_tokenizer import LoeLMBPETokenizer, train_bpe_tokenizer
from evaluate import evaluate_checkpoint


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

    def test_bpe_checkpoint_bundles_tokenizer_and_evaluates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "text.txt"
            tokenizer_path = root / "tokenizer.json"
            checkpoint_path = root / "bpe-model.pt"
            data.write_text("Own words, own model. Café and naïve. " * 100, encoding="utf-8")
            train_bpe_tokenizer(data, tokenizer_path, vocab_size=512)
            args = Namespace(
                data=data, output=checkpoint_path, init_checkpoint=None,
                tokenizer=tokenizer_path, steps=1, batch_size=2,
                sequence_length=8, embedding_dimension=16, attention_heads=4,
                layers=1, learning_rate=3e-4, dropout=0.0,
                eval_interval=1, eval_batches=1, seed=5, device="cpu",
            )
            train(args)
            saved = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
            self.assertEqual(saved["tokenizer_config"]["type"], "bpe")
            self.assertEqual(
                saved["config"]["vocab_size"],
                LoeLMBPETokenizer.from_file(tokenizer_path).vocab_size,
            )
            metrics, _ = evaluate_checkpoint(
                data, checkpoint_path, torch.device("cpu"), full_data=True
            )
            self.assertGreater(metrics["tokens_evaluated"], 0)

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
                    tokenizer=None, steps=1, batch_size=2, sequence_length=8,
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

    def test_lr_schedule_warmup_and_cosine_decay(self):
        from train import get_scheduled_lr
        self.assertAlmostEqual(get_scheduled_lr(5, 100, 1e-3, warmup_steps=10, cosine_lr=True), 5e-4)
        self.assertAlmostEqual(get_scheduled_lr(10, 100, 1e-3, warmup_steps=10, cosine_lr=True), 1e-3)
        self.assertAlmostEqual(
            get_scheduled_lr(100, 100, 1e-3, warmup_steps=10, cosine_lr=True, min_lr_ratio=0.1),
            1e-4,
        )


if __name__ == "__main__":
    unittest.main()
