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
    ("Hello", "Hello! How can I help?"),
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


def make_arithmetic_example(rng: random.Random, operation: str) -> dict[str, Any]:
    if operation == "+":
        a, b = rng.randrange(100), rng.randrange(100)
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
        a, b = rng.randrange(100), rng.randrange(100)
        if a < b:
            a, b = b, a
        answer = a - b
        response = f"{a} - {b} = {answer}. Subtract {b} from {a}. Check: {answer} + {b} = {a}."
    elif operation == "*":
        a, b = rng.randrange(2, 41), rng.randrange(2, 41)
        answer = a * b
        tens, ones = (b // 10) * 10, b % 10
        response = (
            f"{a} × {b} = {answer}. Split {b} into {tens} and {ones}: "
            f"{a} × {tens} = {a * tens}, and {a} × {ones} = {a * ones}. "
            f"Add the partial products: {a * tens} + {a * ones} = {answer}."
        )
    else:
        divisor = rng.randrange(2, 100)
        quotient = rng.randrange(2, 100)
        b = divisor
        answer = quotient
        a = divisor * quotient
        response = f"{a} ÷ {divisor} = {quotient}, because {divisor} × {quotient} = {a}."

    prompt = f"Calculate {a} {operation} {b}. Explain a short method and verify the answer."
    return {"prompt": prompt, "response": response, "operation": operation, "answer": answer}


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


def build_instruction_data(output_dir: Path, train_count: int = 3200,
                           validation_count: int = 400, test_count: int = 400,
                           seed: int = 8102) -> dict[str, Any]:
    if min(train_count, validation_count, test_count) <= 0:
        raise ValueError("All split sizes must be positive.")
    train = make_split(train_count, seed, set()) + [
        {"prompt": prompt, "response": response, "task": "conversation"}
        for prompt, response in DIALOGUE_TRAIN
    ]
    validation = make_split(validation_count, seed + 1,
                            {row["prompt"] for row in train})
    test = make_split(test_count, seed + 2,
                      {row["prompt"] for row in train + validation})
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
    parser.add_argument("--train-count", type=int, default=3200)
    parser.add_argument("--validation-count", type=int, default=400)
    parser.add_argument("--test-count", type=int, default=400)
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
