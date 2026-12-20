import tempfile
import unittest
from pathlib import Path

import torch

from evaluate import evaluate_checkpoint, evaluate_tokens, resolve_checkpoint_path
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

    def test_checkpoint_resolution_uses_explicit_then_environment_then_env_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            explicit = root / "explicit.pt"
            process_env = root / "process.pt"
            env_file_path = root / "dotenv.pt"
            env_file = root / ".env"
            for path in (explicit, process_env, env_file_path):
                path.write_bytes(b"checkpoint")
            env_file.write_text(
                f'export LOELM_CHECKPOINT_PATH="{env_file_path}"\n', encoding="utf-8"
            )

            selected, source = resolve_checkpoint_path(
                explicit, env_file=env_file, environ={"LOELM_CHECKPOINT_PATH": str(process_env)}
            )
            self.assertEqual(selected, explicit.resolve())
            self.assertEqual(source, "--checkpoint")

            selected, source = resolve_checkpoint_path(
                None, env_file=env_file, environ={"LOELM_CHECKPOINT_PATH": str(process_env)}
            )
            self.assertEqual(selected, process_env.resolve())
            self.assertEqual(source, "LOELM_CHECKPOINT_PATH environment variable")

            selected, source = resolve_checkpoint_path(None, env_file=env_file, environ={})
            self.assertEqual(selected, env_file_path.resolve())
            self.assertEqual(source, str(env_file))

    def test_checkpoint_resolution_rejects_missing_or_non_pt_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "No checkpoint selected"):
                resolve_checkpoint_path(None, env_file=root / ".env", environ={})
            dataset = root / "corpus.txt"
            dataset.write_text("not a checkpoint", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"\.pt file"):
                resolve_checkpoint_path(dataset, environ={})
            missing = root / "missing.pt"
            with self.assertRaisesRegex(FileNotFoundError, "does not exist locally"):
                resolve_checkpoint_path(missing, environ={})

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
            self.assertEqual(metrics["checkpoint"], str(checkpoint_path.resolve()))
            self.assertEqual(len(metrics["checkpoint_sha256"]), 64)
            self.assertEqual(len(metrics["evaluation_data_sha256"]), 64)
            self.assertFalse(metrics["checkpoint_experimental_only"])

    def test_rejects_too_short_token_stream(self):
        with self.assertRaises(ValueError):
            evaluate_tokens(self.model, torch.tensor([1]), torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
