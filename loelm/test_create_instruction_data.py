import json
import random
import tempfile
import unittest
from pathlib import Path

from create_instruction_data import (
    build_instruction_data,
    make_arithmetic_example,
    make_exhaustive_splits,
)


class InstructionDataTests(unittest.TestCase):
    def test_generated_examples_have_correct_arithmetic_and_checks(self):
        rng = random.Random(17)
        for operation in ("+", "-", "*", "/"):
            for _ in range(100):
                example = make_arithmetic_example(rng, operation)
                response = example["response"]
                a, b = example["a"], example["b"]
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

    def test_exhaustive_data_covers_each_operation_without_split_overlap(self):
        train, validation, test = make_exhaustive_splits(seed=5)
        self.assertEqual((len(train), len(validation), len(test)), (27406, 3425, 3427))
        train_prompts = {row["prompt"] for row in train}
        validation_prompts = {row["prompt"] for row in validation}
        test_prompts = {row["prompt"] for row in test}
        self.assertFalse(train_prompts & validation_prompts)
        self.assertFalse(train_prompts & test_prompts)
        self.assertFalse(validation_prompts & test_prompts)
        self.assertEqual({row["task"] for row in train}, {"arithmetic"})
        for operation in ("+", "-", "*", "/"):
            self.assertTrue(any(row["operation"] == operation for row in train))
            self.assertTrue(any(row["operation"] == operation for row in validation))
            self.assertTrue(any(row["operation"] == operation for row in test))

    def test_splits_are_reproducible_and_no_arithmetic_prompt_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            first = build_instruction_data(
                output, 80, 20, 20, seed=22,
                arithmetic_format="answer_first", dialogue_set="pilot",
            )
            contents = {name: (output / f"{name}.jsonl").read_text()
                        for name in ("train", "validation", "test")}
            second = build_instruction_data(
                output, 80, 20, 20, seed=22,
                arithmetic_format="answer_first", dialogue_set="pilot",
            )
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
            self.assertEqual(len(splits["train"]), 107)  # 80 arithmetic + 27 dialogue
            self.assertEqual(len(splits["test"]), 24)  # 20 arithmetic + 4 dialogue

    def test_expanded_dialogue_has_no_overlap_and_self_consistent_rubrics(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            report = build_instruction_data(
                output, 40, 12, 12, seed=99,
                arithmetic_format="worked_first", dialogue_set="expanded",
            )
            self.assertEqual(report["arithmetic_format"], "worked_first")
            self.assertEqual(report["dialogue_set"], "expanded")
            self.assertGreaterEqual(report["splits"]["train"]["conversation_examples"], 200)
            self.assertGreaterEqual(report["splits"]["validation"]["conversation_examples"], 20)
            self.assertGreaterEqual(report["splits"]["test"]["conversation_examples"], 40)
            test_rows = [
                json.loads(line)
                for line in (output / "test.jsonl").read_text().splitlines()
            ]
            from evaluate_instruction import check_conversation_rubric, extract_arithmetic_answer
            for row in test_rows:
                if row.get("operation"):
                    self.assertEqual(
                        extract_arithmetic_answer(row["response"], expected_format="worked_first"),
                        row["answer"],
                    )
                    # Intermediate scratchpad text without 'Answer:' must NOT be credited.
                    without_answer = row["response"].split("Answer:")[0]
                    self.assertIsNone(
                        extract_arithmetic_answer(without_answer, expected_format="worked_first")
                    )
                else:
                    rubric = check_conversation_rubric(row["response"], row)
                    self.assertTrue(rubric["rubric_pass"], f"Reference failed rubric: {row}")
                    self.assertFalse(
                        check_conversation_rubric("47 + 85: o 7+5=12. Answer: 132.", row)["rubric_pass"]
                    )


if __name__ == "__main__":
    unittest.main()
