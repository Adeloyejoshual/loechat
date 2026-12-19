"""Unit tests for the modern English corpus, dialogue, division curriculum, and benchmarks."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from loelm.bpe_tokenizer import train_bpe_tokenizer
from loelm.create_division_curriculum import build_division_curriculum
from loelm.evaluate_benchmarks import _has_repetition_loop, check_division_output
from loelm.finetune import encode_instruction
from loelm.prepare_dialogue_data import KNOWLEDGE_EVAL_ITEMS, _norm_key, build_dialogue_dataset
from loelm.prepare_modern_corpus import assign_split, clean_markdown_prose


class ModernPipelineTests(unittest.TestCase):
    def test_clean_markdown_prose_strips_markup_and_templates(self) -> None:
        raw = (
            "---\ntitle: Test Page\nlayout: post\n---\n"
            "# Heading Title\n\n"
            "REMINDERS (Delete this before submitting your pull request)\n\n"
            "Plain language helps everyday readers find what they need and act on it quickly.\n\n"
            "```python\nprint('should be stripped')\n```\n\n"
            "| Col A | Col B |\n| --- | --- |\n| 1 | 2 |\n\n"
            "<!-- secret comment -->\n"
            "Check the [official guide](https://example.com/guide) for _clear_ writing tips.\n"
        )
        cleaned = clean_markdown_prose(raw)
        self.assertIn("Plain language helps everyday readers", cleaned)
        self.assertIn("official guide for clear writing tips", cleaned)
        self.assertNotIn("should be stripped", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertNotIn("secret comment", cleaned)
        self.assertNotIn("REMINDERS", cleaned)
        self.assertNotIn("Col A", cleaned)

    def test_assign_split_is_deterministic_and_disjoint(self) -> None:
        keys = [f"doc-{i}.md" for i in range(200)]
        first = {k: assign_split(k) for k in keys}
        second = {k: assign_split(k) for k in keys}
        self.assertEqual(first, second)
        self.assertTrue({"train", "val", "test"}.issubset(set(first.values())))

    def test_division_curriculum_disjoint_and_self_verified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "div"
            manifest = build_division_curriculum(out, seed=7)
            self.assertTrue(manifest["disjoint_keys_verified"])
            seen: dict[str, set[str]] = {}
            for split in ("train", "val", "test"):
                rows = [json.loads(line) for line in (out / f"{split}.jsonl").read_text().splitlines() if line.strip()]
                seen[split] = {r["key"] for r in rows}
                for row in rows:
                    scored = check_division_output(row["response"], row)
                    self.assertTrue(
                        scored["both_correct"],
                        f"Failed self-check for {row['stage']} {row['key']}: {row['response']}",
                    )
            self.assertTrue(seen["train"].isdisjoint(seen["val"]))
            self.assertTrue(seen["train"].isdisjoint(seen["test"]))
            self.assertTrue(seen["val"].isdisjoint(seen["test"]))

    def test_dialogue_dataset_excludes_eval_prompts_and_arithmetic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tm_dir = Path(tmp) / "tm"
            tm_dir.mkdir()
            for split in ("train", "val", "test"):
                sample = {
                    "conversation_id": f"{split}-1",
                    "domain": "restaurants",
                    "turns": [
                        {"role": "User", "text": f"Hi, looking for lunch in {split} city."},
                        {"role": "Assistant", "text": "Sure, what kind of food would you like?"},
                        {"role": "User", "text": "Something warm and simple."},
                        {"role": "Assistant", "text": "How about a nearby soup and sandwich cafe?"},
                    ],
                }
                (tm_dir / f"{split}.jsonl").write_text(json.dumps(sample) + "\n", encoding="utf-8")
            out = Path(tmp) / "dialogue"
            manifest = build_dialogue_dataset(tm_dir, out, None, tm_train_per_domain=5, original_repeat=1)
            self.assertFalse(manifest["synthetic_arithmetic_included"])
            self.assertEqual(manifest["knowledge_eval_count"], len(KNOWLEDGE_EVAL_ITEMS))
            eval_keys = {_norm_key(i["prompt"]) for i in KNOWLEDGE_EVAL_ITEMS}
            train_rows = [json.loads(l) for l in (out / "train.jsonl").read_text().splitlines() if l.strip()]
            for row in train_rows:
                self.assertEqual(row["task"], "conversation")
                self.assertNotIn(_norm_key(row["prompt"]), eval_keys)

    def test_encode_instruction_preserves_multiturn_without_double_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "train.txt"
            corpus.write_text("User: Hello\nAssistant: Hi there!\n" * 40, encoding="utf-8")
            tok_path = Path(tmp) / "tok.json"
            train_bpe_tokenizer(corpus, tok_path, vocab_size=320, min_frequency=1, split_digits=True)
            from loelm.bpe_tokenizer import LoeLMBPETokenizer
            tok = LoeLMBPETokenizer.from_file(tok_path)
            prompt = "User: My cat is named Luna.\nAssistant: Nice!\nUser: What is her name?\nAssistant:"
            x, y, m = encode_instruction(prompt, "Your cat is named Luna.", tok, 128)
            decoded = tok.decode(x)
            self.assertNotIn("User: User:", decoded)
            self.assertNotIn("Assistant:\nAssistant:", decoded)
            self.assertEqual(len(x), len(y))
            self.assertGreater(sum(m), 0)

    def test_repetition_loop_detector(self) -> None:
        self.assertTrue(_has_repetition_loop("I think so I think so I think so I think so I think so"))
        self.assertFalse(_has_repetition_loop("Plain language helps people understand clear instructions quickly and easily."))


if __name__ == "__main__":
    unittest.main()
