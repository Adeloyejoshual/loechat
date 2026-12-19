import json
import tempfile
import unittest
from pathlib import Path

import torch

from evaluate_prompts import evaluate_prompts, format_prompt, load_prompts
from model import LoeLM, LoeLMConfig


class RealPromptEvaluationTests(unittest.TestCase):
    def test_format_prompt_preserves_multi_turn_history(self):
        transcript = "User: Hi\nAssistant: Hello\nUser: Help me."
        self.assertEqual(format_prompt(transcript), transcript + "\nAssistant:")
        self.assertEqual(format_prompt("Hi"), "User: Hi\nAssistant:")

    def test_loads_fixed_prompt_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prompts.jsonl"
            path.write_text(json.dumps({"task": "math", "prompt": "2+2", "expected_number": 4}) + "\n")
            rows = load_prompts(path)
            self.assertEqual(rows[0]["prompt"], "2+2")

    def test_evaluates_with_local_checkpoint_and_reports_task_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "model.pt"
            prompts = root / "prompts.jsonl"
            model = LoeLM(LoeLMConfig(
                max_sequence_length=16, embedding_dimension=8,
                attention_heads=2, transformer_layers=1, dropout=0.0,
            ))
            model.save_checkpoint(str(checkpoint))
            prompts.write_text(
                json.dumps({"task": "math", "prompt": "What is 2 + 2?", "expected_number": 4}) + "\n"
                + json.dumps({"task": "greeting", "prompt": "Hi", "expected_any": ["hello"]}) + "\n",
                encoding="utf-8",
            )
            report = evaluate_prompts(checkpoint, prompts, torch.device("cpu"), max_new_tokens=2)
            self.assertEqual(report["prompt_count"], 2)
            self.assertEqual(report["by_task"]["math"]["automatic_total"], 1)
            self.assertIn("Smoke test only", report["interpretation"])

    def test_human_review_only_prompt_is_not_given_automatic_score(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "model.pt"
            prompts = root / "prompts.jsonl"
            model = LoeLM(LoeLMConfig(
                max_sequence_length=16, embedding_dimension=8,
                attention_heads=2, transformer_layers=1, dropout=0.0,
            ))
            model.save_checkpoint(str(checkpoint))
            prompts.write_text(json.dumps({
                "task": "conversation", "prompt": "Hello!", "review_only": True,
            }) + "\n", encoding="utf-8")
            report = evaluate_prompts(checkpoint, prompts, torch.device("cpu"), max_new_tokens=2)
            self.assertEqual(report["automatic_check_prompt_count"], 0)
            self.assertIsNone(report["automatic_check_rate"])
            self.assertIsNone(report["results"][0]["passed_automatic_check"])
            self.assertEqual(report["by_task"]["conversation"]["review_only"], 1)

    def test_rejects_malformed_or_unscorable_prompt_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prompts.jsonl"
            path.write_text('{"prompt":"Hi"}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_prompts(path)


if __name__ == "__main__":
    unittest.main()
