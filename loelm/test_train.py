"""Unit tests for LoeLM's text training pipeline."""

import unittest

import torch

from train import get_batch, split_data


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


if __name__ == "__main__":
    unittest.main()
