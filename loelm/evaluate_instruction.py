"""Evaluate exact arithmetic accuracy and held-out conversation responses."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import torch

try:
    from .finetune import read_jsonl
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from finetune import read_jsonl
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint

ANSWER_PATTERN = re.compile(r"Answer:\s*(-?\d+)", re.IGNORECASE)
LEGACY_EQUALS_PATTERN = re.compile(r"=\s*(-?\d+)")
SCRATCHPAD_LEAK_PATTERN = re.compile(
    r"(?:answer\s*:|\bborrow\s+\d|\(w=\d|\(b=0\)|,\s*r=\d|\d\s*[\+\-\*/]\s*\d\s*=)",
    re.IGNORECASE,
)


def extract_arithmetic_answer(text: str, *, expected_format: str | None = None) -> int | None:
    """Strictly extract the predicted final integer without crediting scratchpad steps."""
    matches = ANSWER_PATTERN.findall(text)
    if matches:
        return int(matches[-1])
    if expected_format == "worked_first":
        return None
    legacy = LEGACY_EQUALS_PATTERN.search(text)
    return int(legacy.group(1)) if legacy else None


def check_conversation_rubric(text: str, row: dict[str, Any]) -> dict[str, Any]:
    """Apply an automated proxy rubric (not a substitute for human judgment)."""
    cleaned = text.strip()
    lower = cleaned.lower()
    non_empty = bool(cleaned)
    has_arithmetic_leak = bool(SCRATCHPAD_LEAK_PATTERN.search(cleaned))

    must_contain_any = row.get("must_contain_any") or []
    matched_expected = (
        any(phrase.lower() in lower for phrase in must_contain_any)
        if must_contain_any else non_empty
    )
    must_not_contain = row.get("must_not_contain") or []
    violated_forbidden = any(phrase.lower() in lower for phrase in must_not_contain)

    passed = non_empty and (not has_arithmetic_leak) and matched_expected and (not violated_forbidden)
    return {
        "rubric_pass": passed,
        "non_empty": non_empty,
        "no_arithmetic_leakage": not has_arithmetic_leak,
        "matched_expected": matched_expected,
        "no_forbidden_contradiction": not violated_forbidden,
    }


def _stratified_arithmetic_subset(rows: list[dict[str, Any]], max_count: int) -> list[dict[str, Any]]:
    by_op: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_op.setdefault(str(row.get("operation", "")), []).append(row)
    ops = sorted(by_op.keys())
    selected: list[dict[str, Any]] = []
    idx = 0
    while len(selected) < max_count:
        added = False
        for op in ops:
            if idx < len(by_op[op]) and len(selected) < max_count:
                selected.append(by_op[op][idx])
                added = True
        if not added:
            break
        idx += 1
    return selected


def evaluate(
    checkpoint_path: Path,
    data_path: Path,
    device: torch.device,
    *,
    max_examples: int | None = None,
    max_arithmetic_examples: int | None = None,
    max_new_tokens: int = 120,
    eval_all_conversation: bool = True,
) -> dict[str, Any]:
    model = LoeLM.from_checkpoint(str(checkpoint_path), map_location=device).to(device)
    model.eval()
    tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    all_rows = read_jsonl(data_path)
    if max_examples is not None:
        rows = all_rows[:max_examples]
        if eval_all_conversation:
            seen_prompts = {r["prompt"] for r in rows}
            for r in all_rows:
                if r.get("task") == "conversation" and r["prompt"] not in seen_prompts:
                    rows.append(r)
                    seen_prompts.add(r["prompt"])
    elif max_arithmetic_examples is not None:
        arith = [r for r in all_rows if r.get("operation")]
        conv = [r for r in all_rows if not r.get("operation")]
        rows = _stratified_arithmetic_subset(arith, max_arithmetic_examples) + conv
    else:
        rows = all_rows

    correct_by_operation: dict[str, list[int]] = {}
    conv_results: list[dict[str, Any]] = []
    conv_by_category: dict[str, list[int]] = {}
    arithmetic_samples: list[dict[str, Any]] = []
    conversation_samples: list[dict[str, Any]] = []

    with torch.inference_mode():
        for row in rows:
            prompt_text = f"User: {row['prompt'].strip()}\nAssistant:"
            prompt_ids = tokenizer.encode(prompt_text, add_bos=True)
            prompt_ids = prompt_ids[-(model.config.max_sequence_length - 1):]
            inputs = torch.tensor([prompt_ids], dtype=torch.long, device=device)
            generated = model.generate(
                inputs,
                max_new_tokens=max_new_tokens,
                temperature=1.0,
                top_k=1,
                eos_token_id=tokenizer.eos_token_id,
            )
            output_ids = generated[0, len(prompt_ids):].tolist()
            text = tokenizer.decode(output_ids).strip()
            operation = row.get("operation")
            if operation:
                predicted = extract_arithmetic_answer(text, expected_format=row.get("format"))
                correct = (predicted == int(row["answer"])) if predicted is not None else False
                correct_by_operation.setdefault(str(operation), []).append(int(correct))
                if len(arithmetic_samples) < 12:
                    arithmetic_samples.append({
                        "prompt": row["prompt"],
                        "operation": operation,
                        "expected": row["answer"],
                        "predicted": predicted,
                        "generated": text,
                        "exact_arithmetic_match": correct,
                    })
            else:
                rubric = check_conversation_rubric(text, row)
                conv_results.append(rubric)
                category = str(row.get("category", "general"))
                conv_by_category.setdefault(category, []).append(int(rubric["rubric_pass"]))
                conversation_samples.append({
                    "prompt": row["prompt"],
                    "category": category,
                    "expected": row["response"],
                    "generated": text,
                    **rubric,
                })

    arithmetic = [value for values in correct_by_operation.values() for value in values]
    conv_count = len(conv_results)
    conv_passed = sum(1 for r in conv_results if r["rubric_pass"])
    arith_passed = sum(arithmetic)
    total_scored = len(arithmetic) + conv_count

    return {
        "checkpoint": str(checkpoint_path),
        "examples_evaluated": len(rows),
        "max_new_tokens": max_new_tokens,
        "arithmetic_examples": len(arithmetic),
        "arithmetic_correct": arith_passed,
        "exact_result_accuracy": arith_passed / len(arithmetic) if arithmetic else None,
        "accuracy_by_operation": {
            operation: {
                "correct": sum(values),
                "total": len(values),
                "accuracy": sum(values) / len(values),
            }
            for operation, values in sorted(correct_by_operation.items())
        },
        "conversation_examples": conv_count,
        "conversation_rubric_passed": conv_passed,
        "conversation_rubric_pass_rate": conv_passed / conv_count if conv_count else None,
        "conversation_non_empty_rate": (
            sum(1 for r in conv_results if r["non_empty"]) / conv_count if conv_count else None
        ),
        "conversation_no_arithmetic_leakage_rate": (
            sum(1 for r in conv_results if r["no_arithmetic_leakage"]) / conv_count if conv_count else None
        ),
        "conversation_by_category": {
            category: {
                "passed": sum(values),
                "total": len(values),
                "pass_rate": sum(values) / len(values),
            }
            for category, values in sorted(conv_by_category.items())
        },
        "balanced_good_response_rate": (
            0.5 * (arith_passed / len(arithmetic)) + 0.5 * (conv_passed / conv_count)
            if arithmetic and conv_count else (
                (arith_passed + conv_passed) / total_scored if total_scored else None
            )
        ),
        "conversation_rubric_note": (
            "Automated intent/anti-contradiction rubric checks are proxy metrics only; "
            "always inspect conversation_samples manually before claiming quality."
        ),
        "arithmetic_samples": arithmetic_samples,
        "conversation_samples": conversation_samples,
        "samples": arithmetic_samples[:8] + conversation_samples[:4],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--max-examples", type=int)
    parser.add_argument("--max-arithmetic-examples", type=int)
    parser.add_argument("--max-new-tokens", type=int, default=120)
    args = parser.parse_args()
    if args.max_examples is not None and args.max_examples <= 0:
        raise SystemExit("--max-examples must be positive")
    if args.max_arithmetic_examples is not None and args.max_arithmetic_examples <= 0:
        raise SystemExit("--max-arithmetic-examples must be positive")
    if args.max_new_tokens <= 0:
        raise SystemExit("--max-new-tokens must be positive")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested, but no CUDA-enabled GPU is available.")
    try:
        result = evaluate(
            args.checkpoint,
            args.data,
            torch.device(args.device),
            max_examples=args.max_examples,
            max_arithmetic_examples=args.max_arithmetic_examples,
            max_new_tokens=args.max_new_tokens,
        )
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Instruction evaluation error: {error}") from error
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
