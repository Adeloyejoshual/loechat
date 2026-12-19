import json
import tempfile
import unittest
from pathlib import Path

from create_instruction_data import build_instruction_data, make_arithmetic_example
import random


class InstructionDataTests(unittest.TestCase):
    def test_generated_examples_have_correct_arithmetic_and_checks(self):
        rng = random.Random(17)
        for operation in ("+", "-", "*", "/"):
            for _ in range(100):
                example = make_arithmetic_example(rng, operation)
                prompt = example["prompt"]
                response = example["response"]
                import re
                numbers = [int(value) for value in re.findall(r"-?\d+", prompt)]
                a, b = numbers[:2]
                if operation == "+":
                    expected = a + b
                elif operation == "-":
                    expected = a - b
                elif operation == "*":
                    expected = a * b
                else:
                    expected = a // b
                self.assertEqual(example["answer"], expected)
                self.assertIn(str(expected), response)

    def test_splits_are_reproducible_and_no_arithmetic_prompt_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            first = build_instruction_data(output, 80, 20, 20, seed=22)
            contents = {name: (output / f"{name}.jsonl").read_text()
                        for name in ("train", "validation", "test")}
            second = build_instruction_data(output, 80, 20, 20, seed=22)
            self.assertEqual(first, second)
            self.assertEqual(contents, {name: (output / f"{name}.jsonl").read_text()
                                        for name in contents})
            splits = {
                name: [json.loads(line) for line in (output / f"{name}.jsonl").read_text().splitlines()]
                for name in contents
            }
            train_prompts = {row["prompt"] for row in splits["train"]}
            val_prompts = {row["prompt"] for row in splits["validation"]}
            test_math = {row["prompt"] for row in splits["test"] if row.get("operation")}
            self.assertFalse(train_prompts & val_prompts)
            self.assertFalse(train_prompts & test_math)
            self.assertEqual(len(splits["train"]), 100)  # 80 arithmetic + 20 dialogue
            self.assertEqual(len(splits["test"]), 24)  # 20 arithmetic + 4 dialogue


if __name__ == "__main__":
    unittest.main()
