import csv
import hashlib
import json
import random
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import torch

from finetune import (
    collate_examples,
    encode_instruction,
    sample_training_batch,
    train,
)
from model import LoeLM, LoeLMConfig
from tokenizer import LoeLMTokenizer
from data_isolation import EXPERIMENTAL_RUN_ROOT
from checkpoint_guard import reject_experimental_checkpoint


def write_valid_manifest(path: Path) -> None:
    fields = [
        "dataset_name", "document_id", "source_category", "source_url",
        "source_revision", "file_name", "content_sha256", "language_code",
        "source_encoding", "license", "permitted_use", "attribution_required",
        "rights_review_status", "rights_reviewed_by", "rights_reviewed_on",
        "rights_review_notes", "split", "notes",
    ]
    row = {
        "dataset_name": "Unit-test verified source", "document_id": "test-source-1",
        "source_category": "education", "source_url": "https://example.org/source",
        "source_revision": "test-revision-1", "file_name": "source.txt",
        "content_sha256": "a" * 64, "language_code": "en", "source_encoding": "utf-8",
        "license": "CC0 1.0", "permitted_use": "public-domain",
        "attribution_required": "no", "rights_review_status": "approved",
        "rights_reviewed_by": "reviewer-test", "rights_reviewed_on": "2026-12-19",
        "rights_review_notes": (
            "License verification: verified; scope=document; evidence=https://example.org/license\n"
            "Content completeness: complete; evidence=https://example.org/source\n"
            "Third-party rights: none; evidence=https://example.org/source\n"
            "Attribution verification: verified; evidence=https://example.org/source"
        ),
        "split": "train", "notes": "",
    }
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerow(row)


class InstructionFineTuneTests(unittest.TestCase):
    def test_task_balanced_sampler_reserves_chat_examples(self):
        rows = ([{"task": "arithmetic", "prompt": f"q{i}", "response": "a"}
                 for i in range(100)] +
                [{"task": "conversation", "prompt": "Hey", "response": "Hi!"}])
        batch = sample_training_batch(rows, 8, random.Random(3), 0.25)
        self.assertEqual(sum(row["task"] == "conversation" for row in batch), 2)
        self.assertEqual(len(batch), 8)

    def test_operation_balanced_sampler_and_equal_example_weight(self):
        rows = (
            [{"task": "arithmetic", "operation": "+", "prompt": f"+{i}", "response": "123456"} for i in range(40)]
            + [{"task": "arithmetic", "operation": "-", "prompt": f"-{i}", "response": "123456"} for i in range(5)]
            + [{"task": "arithmetic", "operation": "*", "prompt": f"*{i}", "response": "123456"} for i in range(40)]
            + [{"task": "arithmetic", "operation": "/", "prompt": f"/{i}", "response": "123456"} for i in range(40)]
            + [{"task": "conversation", "prompt": "Hi", "response": "Hey"}]
        )
        batch = sample_training_batch(
            rows, 12, random.Random(9), 0.33, balance_operations=True
        )
        self.assertEqual(sum(r["task"] == "conversation" for r in batch), 4)
        for op in ("+", "-", "*", "/"):
            self.assertEqual(sum(r.get("operation") == op for r in batch), 2)

        tokenizer = LoeLMTokenizer()
        pair = [
            {"prompt": "Hi", "response": "Hey"},
            {"prompt": "Calc", "response": "This is a much longer answer string."},
        ]
        x, y, mask = collate_examples(
            pair, tokenizer, 128, torch.device("cpu"),
            dynamic_padding=True, equal_example_weight=True,
        )
        self.assertLess(x.shape[1], 128)
        self.assertAlmostEqual(float(mask[0].sum().item()), 1.0, places=5)
        self.assertAlmostEqual(float(mask[1].sum().item()), 1.0, places=5)

    def test_parse_operation_weights_and_save_last(self):
        from finetune import parse_operation_weights
        self.assertEqual(
            parse_operation_weights("+:1,-:1,*:3,/:4"),
            {"+": 1.0, "-": 1.0, "*": 3.0, "/": 4.0},
        )
        with self.assertRaises(ValueError):
            parse_operation_weights("+:0")
        with self.assertRaises(ValueError):
            parse_operation_weights("invalid")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base_path = root / "base.pt"
            train_path = root / "train.jsonl"
            validation_path = root / "validation.jsonl"
            manifest_path = root / "manifest.csv"
            write_valid_manifest(manifest_path)
            best_path = root / "best.pt"
            last_path = root / "last.pt"
            base_model = LoeLM(LoeLMConfig(
                max_sequence_length=32, embedding_dimension=8,
                attention_heads=2, transformer_layers=1, dropout=0.0,
            ))
            base_model.save_checkpoint(str(base_path))
            examples = [
                {"prompt": "What is 2 + 3?", "response": "Answer: 5.", "operation": "+", "task": "arithmetic"},
                {"prompt": "Hi", "response": "Hello!", "task": "conversation"},
            ]
            for path in (train_path, validation_path):
                path.write_text("\n".join(json.dumps(row) for row in examples) + "\n", encoding="utf-8")
            args = Namespace(
                base_checkpoint=base_path, train_data=train_path,
                validation_data=validation_path, data_manifest=manifest_path,
                output=best_path, save_last=last_path, steps=1, batch_size=2,
                sequence_length=16, learning_rate=1e-4, eval_interval=1,
                eval_batches=1, seed=2, device="cpu", operation_weights="+:1,*:2",
            )
            train(args)
            self.assertTrue(best_path.is_file())
            self.assertTrue(last_path.is_file())

    def test_loss_mask_excludes_prompt_and_includes_answer_and_eos(self):
        tokenizer = LoeLMTokenizer()
        x, y, mask = encode_instruction("What is 2 + 3?", "2 + 3 = 5.", tokenizer, 64)
        prefix = tokenizer.encode("User: What is 2 + 3?\nAssistant:")
        answer = tokenizer.encode("2 + 3 = 5.")
        self.assertEqual(len(x), len(y))
        self.assertEqual(mask, [0.0] * len(prefix) + [1.0] * (len(answer) + 1))
        self.assertEqual(y[-1], tokenizer.eos_token_id)

    def test_long_assistant_response_is_rejected_instead_of_silently_truncated(self):
        tokenizer = LoeLMTokenizer()
        with self.assertRaisesRegex(ValueError, "increase context"):
            encode_instruction("Q?", "an answer that is much too long", tokenizer, 12)

    def test_batch_padding_has_zero_loss_weight(self):
        tokenizer = LoeLMTokenizer()
        rows = [
            {"prompt": "short", "response": "yes"},
            {"prompt": "a much longer prompt", "response": "a longer answer"},
        ]
        inputs, targets, mask = collate_examples(rows, tokenizer, 64, torch.device("cpu"))
        self.assertEqual(tuple(inputs.shape), (2, 64))
        self.assertEqual(tuple(targets.shape), (2, 64))
        self.assertEqual(tuple(mask.shape), (2, 64))
        for row in range(2):
            real = int(targets[row].ne(tokenizer.pad_token_id).sum())
            self.assertTrue(torch.all(mask[row, real:] == 0))

    def test_tiny_sft_run_writes_isolated_experimental_checkpoint(self):
        EXPERIMENTAL_RUN_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=EXPERIMENTAL_RUN_ROOT) as directory:
            root = Path(directory)
            base_path = root / "base.pt"
            train_path = root / "train.jsonl"
            validation_path = root / "validation.jsonl"
            output_path = root / "sft.pt"
            manifest_path = root / "dataset-report.json"
            write_valid_manifest(manifest_path)
            base_model = LoeLM(LoeLMConfig(
                max_sequence_length=32, embedding_dimension=8,
                attention_heads=2, transformer_layers=1, dropout=0.0,
            ))
            base_model.save_checkpoint(str(base_path))
            examples = [{"prompt": "What is two plus two?", "response": "Two plus two equals four."}]
            for path in (train_path, validation_path):
                path.write_text("\n".join(json.dumps(row) for row in examples) + "\n",
                                encoding="utf-8")
            args = Namespace(
                base_checkpoint=base_path, train_data=train_path,
                validation_data=validation_path, output=output_path,
                data_manifest=manifest_path,
                steps=1, batch_size=1, sequence_length=32,
                learning_rate=1e-4, eval_interval=1, eval_batches=1,
                seed=2, device="cpu",
            )
            train(args, experimental_only=True)
            saved = torch.load(output_path, map_location="cpu", weights_only=True)
            restored = LoeLM.from_checkpoint(str(output_path))
            self.assertEqual(saved["fine_tune_task"],
                             "instruction-response loss masking; only assistant tokens scored")
            self.assertTrue(saved["experimental_only"])
            with self.assertRaises(RuntimeError):
                reject_experimental_checkpoint(saved)
            self.assertEqual(saved["training_data_sha256"], hashlib.sha256(train_path.read_bytes()).hexdigest())
            self.assertEqual(saved["validation_data_sha256"], hashlib.sha256(validation_path.read_bytes()).hexdigest())
            self.assertEqual(saved["data_manifest_sha256"], hashlib.sha256(manifest_path.read_bytes()).hexdigest())
            self.assertEqual(saved["learning_rate"], 1e-4)
            self.assertEqual(saved["best_checkpoint_step"], saved["best_step"])
            self.assertEqual(restored.config.vocab_size, base_model.config.vocab_size)
            with self.assertRaises(FileExistsError):
                train(args, experimental_only=True)


if __name__ == "__main__":
    unittest.main()
