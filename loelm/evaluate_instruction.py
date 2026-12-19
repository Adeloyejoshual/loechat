"""Evaluate exact arithmetic answers and inspect generated responses."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import torch

try:
    from .finetune import read_jsonl
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from finetune import read_jsonl
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint


def evaluate(checkpoint_path: Path, data_path: Path, device: torch.device,
             *, max_examples: int | None = None) -> dict:
    model = LoeLM.from_checkpoint(str(checkpoint_path), map_location=device).to(device)
    model.eval()
    tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    rows = read_jsonl(data_path)
    if max_examples is not None:
        rows = rows[:max_examples]
    prompt_texts = [f"User: {row['prompt']}\nAssistant:" for row in rows]
    correct_by_operation: dict[str, list[int]] = {}
    samples = []

    with torch.inference_mode():
        for row, prompt_text in zip(rows, prompt_texts):
            prompt_ids = tokenizer.encode(prompt_text, add_bos=True)
            prompt_ids = prompt_ids[-(model.config.max_sequence_length - 1):]
            inputs = torch.tensor([prompt_ids], dtype=torch.long, device=device)
            generated = model.generate(
                inputs, max_new_tokens=80, temperature=1.0, top_k=1,
                eos_token_id=tokenizer.eos_token_id,
            )
            output_ids = generated[0, len(prompt_ids):].tolist()
            text = tokenizer.decode(output_ids).strip()
            operation = row.get("operation")
            if operation:
                match = re.search(r"=\s*(-?\d+)", text)
                correct = int(match.group(1)) == int(row["answer"]) if match else False
                correct_by_operation.setdefault(operation, []).append(int(correct))
            else:
                correct = None
            if len(samples) < 12:
                samples.append({
                    "prompt": row["prompt"],
                    "expected": row.get("answer", row["response"]),
                    "generated": text,
                    "exact_arithmetic_match": correct,
                })

    arithmetic = [value for values in correct_by_operation.values() for value in values]
    return {
        "checkpoint": str(checkpoint_path),
        "examples_evaluated": len(rows),
        "arithmetic_examples": len(arithmetic),
        "exact_result_accuracy": sum(arithmetic) / len(arithmetic) if arithmetic else None,
        "accuracy_by_operation": {
            operation: sum(values) / len(values)
            for operation, values in sorted(correct_by_operation.items())
        },
        "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--max-examples", type=int)
    args = parser.parse_args()
    if args.max_examples is not None and args.max_examples <= 0:
        raise SystemExit("--max-examples must be positive")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested, but no CUDA-enabled GPU is available.")
    try:
        result = evaluate(args.checkpoint, args.data, torch.device(args.device),
                          max_examples=args.max_examples)
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Instruction evaluation error: {error}") from error
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
