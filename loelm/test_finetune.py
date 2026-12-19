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


class InstructionFineTuneTests(unittest.TestCase):
    def test_task_balanced_sampler_reserves_chat_examples(self):
        rows = ([{"task": "arithmetic", "prompt": f"q{i}", "response": "a"}
                 for i in range(100)] +
                [{"task": "conversation", "prompt": "Hey", "response": "Hi!"}])
        batch = sample_training_batch(rows, 8, random.Random(3), 0.25)
        self.assertEqual(sum(row["task"] == "conversation" for row in batch), 2)
        self.assertEqual(len(batch), 8)

    def test_loss_mask_excludes_prompt_and_includes_answer_and_eos(self):
        tokenizer = LoeLMTokenizer()
        x, y, mask = encode_instruction("What is 2 + 3?", "2 + 3 = 5.", tokenizer, 64)
        prefix = tokenizer.encode("User: What is 2 + 3?\nAssistant:")
        answer = tokenizer.encode("2 + 3 = 5.")
        self.assertEqual(len(x), len(y))
        self.assertEqual(mask, [0.0] * len(prefix) + [1.0] * (len(answer) + 1))
        self.assertEqual(y[-1], tokenizer.eos_token_id)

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

    def test_tiny_sft_run_writes_loadable_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base_path = root / "base.pt"
            train_path = root / "train.jsonl"
            validation_path = root / "validation.jsonl"
            output_path = root / "sft.pt"
            manifest_path = root / "dataset-report.json"
            manifest_path.write_text('{"source":"curated test examples"}', encoding="utf-8")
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
                steps=1, batch_size=1, sequence_length=16,
                learning_rate=1e-4, eval_interval=1, eval_batches=1,
                seed=2, device="cpu",
            )
            train(args)
            saved = torch.load(output_path, map_location="cpu", weights_only=True)
            restored = LoeLM.from_checkpoint(str(output_path))
            self.assertEqual(saved["fine_tune_task"],
                             "instruction-response loss masking; only assistant tokens scored")
            self.assertEqual(saved["training_data_sha256"], hashlib.sha256(train_path.read_bytes()).hexdigest())
            self.assertEqual(saved["validation_data_sha256"], hashlib.sha256(validation_path.read_bytes()).hexdigest())
            self.assertEqual(saved["data_manifest_sha256"], hashlib.sha256(manifest_path.read_bytes()).hexdigest())
            self.assertEqual(saved["learning_rate"], 1e-4)
            self.assertEqual(saved["best_checkpoint_step"], saved["best_step"])
            self.assertEqual(restored.config.vocab_size, base_model.config.vocab_size)
            with self.assertRaises(FileExistsError):
                train(args)


if __name__ == "__main__":
    unittest.main()
