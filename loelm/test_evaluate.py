import tempfile
import unittest
from pathlib import Path

import torch

from evaluate import evaluate_checkpoint, evaluate_tokens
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

    def test_full_data_scores_entire_dedicated_holdout_file(self):
        with tempfile.TemporaryDirectory() as directory:
            data_path = Path(directory) / "heldout.txt"
            checkpoint_path = Path(directory) / "model.pt"
            data_path.write_text("Held out text", encoding="utf-8")
            self.model.save_checkpoint(str(checkpoint_path))
            metrics, _ = evaluate_checkpoint(
                data_path, checkpoint_path, torch.device("cpu"), full_data=True
            )
            self.assertEqual(metrics["tokens_evaluated"], len("Held out text") + 1)
            self.assertIn("full supplied corpus", metrics["evaluation_split"])

    def test_rejects_too_short_token_stream(self):
        with self.assertRaises(ValueError):
            evaluate_tokens(self.model, torch.tensor([1]), torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
