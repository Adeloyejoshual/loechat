import unittest

import torch

from evaluate import evaluate_tokens
from model import LoeLM, LoeLMConfig


class LoeLMEvaluationTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(11)
        self.model = LoeLM(
            LoeLMConfig(
                max_sequence_length=8,
                embedding_dimension=16,
                attention_heads=4,
                transformer_layers=1,
                dropout=0.0,
            )
        )

    def test_reports_loss_perplexity_and_token_count(self):
        tokens = torch.tensor([257, 65, 66, 67, 68, 69, 258], dtype=torch.long)
        metrics = evaluate_tokens(self.model, tokens, torch.device("cpu"))
        self.assertEqual(metrics["tokens_evaluated"], 6)
        self.assertGreater(metrics["loss"], 0)
        self.assertGreaterEqual(metrics["perplexity"], 1)

    def test_scores_each_target_token_once_across_windows(self):
        tokens = torch.arange(20, dtype=torch.long)
        metrics = evaluate_tokens(self.model, tokens, torch.device("cpu"))
        self.assertEqual(metrics["tokens_evaluated"], 19)

    def test_rejects_too_short_token_stream(self):
        with self.assertRaises(ValueError):
            evaluate_tokens(self.model, torch.tensor([1]), torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
