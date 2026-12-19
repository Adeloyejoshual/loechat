"""Create a small first-party arithmetic and conversation SFT pilot dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Any

OPERATIONS = ("+", "-", "*", "/")

DIALOGUE_TRAIN = [
    ("Hey", "Hey! What can I help you with?"),
    ("Hi", "Hi! What would you like to work on?"),
    ("Hello", "Hello! It's nice to hear from you. How can I help today?"),
    ("Hello!", "Hello! It's nice to hear from you. What would you like help with?"),
    ("Hello there", "Hello there! How can I make your day a little easier?"),
    ("Good day", "Good day! What would you like to talk about?"),
    ("Hey LoeLM", "Hey! I'm glad you're here. What can I help you with?"),
    ("Hi LoeLM", "Hi! It's good to hear from you. What would you like to work on?"),
    ("Hello, how are you?", "Hello! I'm ready to help, thanks for asking. How are you doing?"),
    ("Just saying hello", "Hello! Thanks for stopping by. What would you like to chat about?"),
    ("How are you doing", "I'm doing well and ready to help. What would you like to work on?"),
    ("How are you?", "I'm ready to help. What would you like to talk about?"),
    ("What can you help me with?", "I can help explain ideas, work through problems, and draft or revise text. I can still make mistakes."),
    ("Are you always correct?", "No. I can make mistakes, so important answers should be checked."),
    ("What should you do if you are unsure?", "I should say what I am uncertain about instead of making up an answer."),
    ("Can you solve a math problem?", "Yes. Share the problem and I can show a short method and check the result."),
    ("Can you explain your answer?", "Yes. I can give the key steps and a concise explanation."),
    ("Do you know everything?", "No. My knowledge is limited, and I should be clear when I do not know."),
    ("Thanks", "You're welcome!"),
    ("Thank you for your help", "You're welcome. Let me know if you want to work through anything else."),
    ("Good morning", "Good morning! What can I help you with?"),
    ("Good evening", "Good evening! What would you like to work on?"),
    ("I made a mistake", "That's okay. Tell me what happened and we can look at it together."),
    ("Please be concise", "Understood. I'll keep the answer brief."),
    ("I don't understand", "Tell me which part is unclear, and I'll try a simpler explanation."),
    ("Can you check my calculation?", "Yes. Send the calculation and I'll verify it step by step."),
    ("What are you?", "I'm LoeLM, a language model trained from scratch for the LoeChat project. I can make mistakes."),
]

DIALOGUE_TEST = [
    {"prompt": "Hi there!", "response": "Hi! What would you like to work on?"},
    {"prompt": "How's it going?", "response": "I'm ready to help. What would you like to talk about?"},
    {"prompt": "What should you do when you don't know something?", "response": "I should say what I am uncertain about instead of making up an answer."},
    {"prompt": "Can I trust every answer?", "response": "No. I can make mistakes, so important answers should be checked."},
]


def format_arithmetic_example(rng: random.Random, operation: str,
                              a: int, b: int) -> dict[str, Any]:
    if operation == "+":
        answer = a + b
        ones = a % 10 + b % 10
        carry = ones // 10
        tens = a // 10 + b // 10 + carry
        response = (
            f"{a} + {b} = {answer}. Add the ones: {a % 10} + {b % 10} = {ones}, "
            f"so carry {carry} ten{'s' if carry != 1 else ''}. Then add the tens: "
            f"{a // 10} + {b // 10} + {carry} = {tens}. Check: {answer} - {b} = {a}."
        )
    elif operation == "-":
        answer = a - b
        response = f"{a} - {b} = {answer}. Subtract {b} from {a}. Check: {answer} + {b} = {a}."
    elif operation == "*":
        answer = a * b
        tens, ones = (b // 10) * 10, b % 10
        response = (
            f"{a} × {b} = {answer}. Split {b} into {tens} and {ones}: "
            f"{a} × {tens} = {a * tens}, and {a} × {ones} = {a * ones}. "
            f"Add the partial products: {a * tens} + {a * ones} = {answer}."
        )
    elif operation == "/":
        if b == 0 or a % b:
            raise ValueError("Division examples must have a non-zero divisor and exact quotient.")
        answer = a // b
        response = f"{a} ÷ {b} = {answer}, because {b} × {answer} = {a}."
    else:
        raise ValueError(f"Unsupported arithmetic operation: {operation}")

    prompt_templates = {
        "+": [
            "Calculate {a} + {b}. Explain a short method and verify the answer.",
            "What is {a} plus {b}? Show the main steps and check your result.",
            "Work out {a} + {b}; give a brief explanation and a check.",
            "Find the sum of {a} and {b}. How can you verify it?",
        ],
        "-": [
            "Calculate {a} - {b}. Explain a short method and verify the answer.",
            "What is {a} minus {b}? Show the main steps and check your result.",
            "Work out {a} - {b}; give a brief explanation and a check.",
            "Find the difference between {a} and {b}. How can you verify it?",
        ],
        "*": [
            "Calculate {a} × {b}. Explain a short method and verify the answer.",
            "What is {a} times {b}? Show the main steps and check your result.",
            "Work out {a} × {b}; give a brief explanation and a check.",
            "Find the product of {a} and {b}. How can you verify it?",
        ],
        "/": [
            "Calculate {a} ÷ {b}. Explain a short method and verify the answer.",
            "What is {a} divided by {b}? Show the main steps and check your result.",
            "Work out {a} ÷ {b}; give a brief explanation and a check.",
            "Find how many times {b} goes into {a}. How can you verify it?",
        ],
    }
    prompt = rng.choice(prompt_templates[operation]).format(a=a, b=b)
    return {"prompt": prompt, "response": response, "operation": operation,
            "a": a, "b": b, "answer": answer, "task": "arithmetic"}


def make_arithmetic_example(rng: random.Random, operation: str) -> dict[str, Any]:
    if operation == "+":
        a, b = rng.randrange(100), rng.randrange(100)
    elif operation == "-":
        a, b = rng.randrange(100), rng.randrange(100)
        if a < b:
            a, b = b, a
    elif operation == "*":
        a, b = rng.randrange(2, 100), rng.randrange(2, 100)
    elif operation == "/":
        b = rng.randrange(2, 100)
        a = b * rng.randrange(2, 100)
    else:
        raise ValueError(f"Unsupported arithmetic operation: {operation}")
    return format_arithmetic_example(rng, operation, a, b)


def make_split(count: int, seed: int, excluded: set[str]) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    examples: list[dict[str, Any]] = []
    used = set(excluded)
    attempts = 0
    while len(examples) < count:
        attempts += 1
        if attempts > count * 100:
            raise RuntimeError("Could not construct enough unique arithmetic examples.")
        operation = OPERATIONS[len(examples) % len(OPERATIONS)]
        example = make_arithmetic_example(rng, operation)
        if example["prompt"] in used:
            continue
        used.add(example["prompt"])
        examples.append(example)
    return examples


def write_jsonl(path: Path, examples: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for example in examples:
            handle.write(json.dumps(example, ensure_ascii=False) + "\n")


def make_exhaustive_splits(seed: int) -> tuple[list[dict[str, Any]], ...]:
    """Enumerate all supported two-digit arithmetic facts, then split by fact."""
    rng = random.Random(seed)
    by_operation: dict[str, list[dict[str, Any]]] = {op: [] for op in OPERATIONS}
    for a in range(100):
        for b in range(100):
            by_operation["+"].append(format_arithmetic_example(rng, "+", a, b))
            if a >= b:
                by_operation["-"].append(format_arithmetic_example(rng, "-", a, b))
    for a in range(2, 100):
        for b in range(2, 100):
            by_operation["*"].append(format_arithmetic_example(rng, "*", a, b))
            by_operation["/"].append(format_arithmetic_example(rng, "/", a * b, a))

    train: list[dict[str, Any]] = []
    validation: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    for rows in by_operation.values():
        rng.shuffle(rows)
        train_end = int(len(rows) * 0.8)
        validation_end = int(len(rows) * 0.9)
        train.extend(rows[:train_end])
        validation.extend(rows[train_end:validation_end])
        test.extend(rows[validation_end:])
    return train, validation, test


def build_instruction_data(output_dir: Path, train_count: int | None = None,
                           validation_count: int | None = None, test_count: int | None = None,
                           seed: int = 8102) -> dict[str, Any]:
    sizes = (train_count, validation_count, test_count)
    if all(size is None for size in sizes):
        train, validation, test = make_exhaustive_splits(seed)
        strategy = "all supported two-digit operation facts; stratified 80/10/10 by operation"
    elif any(size is None or size <= 0 for size in sizes):
        raise ValueError("Provide all three positive split sizes, or omit all for exhaustive data.")
    else:
        train = make_split(train_count, seed, set())
        validation = make_split(validation_count, seed + 1,
                                {row["prompt"] for row in train})
        test = make_split(test_count, seed + 2,
                          {row["prompt"] for row in train + validation})
        strategy = "random unique examples with prompt-level split exclusion"

    train.extend({"prompt": prompt, "response": response, "task": "conversation"}
                 for prompt, response in DIALOGUE_TRAIN)
    # These prompts are deliberately held out from fine-tuning.
    test.extend({**row, "task": "conversation"} for row in DIALOGUE_TEST)
    rng = random.Random(seed + 3)
    rng.shuffle(train)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, rows in (("train", train), ("validation", validation), ("test", test)):
        path = output_dir / f"{name}.jsonl"
        write_jsonl(path, rows)
        paths[name] = {
            "path": str(path),
            "examples": len(rows),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    report = {
        "dataset": "LoeLM first-party generated arithmetic and dialogue pilot",
        "rights": "Generated from local code/templates and elementary arithmetic; no third-party model, API, chat logs, or text corpus used.",
        "seed": seed,
        "split_strategy": strategy,
        "splits": paths,
        "notes": "Synthetic arithmetic is narrow and templatic. This pilot does not establish general reasoning ability.",
    }
    (output_dir / "dataset_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/instructions"))
    parser.add_argument("--train-count", type=int,
                        help="Optional random pilot size; omit all count flags for exhaustive splits.")
    parser.add_argument("--validation-count", type=int)
    parser.add_argument("--test-count", type=int)
    parser.add_argument("--seed", type=int, default=8102)
    args = parser.parse_args()
    try:
        report = build_instruction_data(args.output_dir, args.train_count,
                                        args.validation_count, args.test_count, args.seed)
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Instruction data generation error: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
