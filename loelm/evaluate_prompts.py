"""Run a fixed first-party real-prompt smoke benchmark on local LoeLM weights."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import torch

try:
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint


def load_prompts(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Prompt benchmark not found: {path}")
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON at {path}:{line_number}") from error
        if not isinstance(row.get("prompt"), str) or not row["prompt"].strip():
            raise ValueError(f"Missing prompt at {path}:{line_number}")
        has_auto_criterion = ("expected_number" in row or bool(row.get("expected_any")))
        if not has_auto_criterion and row.get("review_only") is not True:
            raise ValueError(f"Missing expected criterion or review_only=true at {path}:{line_number}")
        if row.get("expected_any") is not None and (
                not isinstance(row["expected_any"], list)
                or not row["expected_any"]
                or not all(isinstance(term, str) and term for term in row["expected_any"])):
            raise ValueError(f"Invalid expected_any criterion at {path}:{line_number}")
        rows.append(row)
    if not rows:
        raise ValueError("Prompt benchmark has no examples.")
    return rows


def format_prompt(prompt: str) -> str:
    """Format one user turn or preserve an explicit multi-turn transcript."""
    if prompt.lstrip().startswith("User:"):
        return prompt.rstrip() + "\nAssistant:"
    return f"User: {prompt}\nAssistant:"


def evaluate_prompts(checkpoint_path: Path, prompt_path: Path,
                     device: torch.device, max_new_tokens: int = 80) -> dict:
    model = LoeLM.from_checkpoint(str(checkpoint_path), map_location=device).to(device)
    model.eval()
    tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    rows = load_prompts(prompt_path)
    results = []
    with torch.inference_mode():
        for row in rows:
            prompt_ids = tokenizer.encode(
                format_prompt(row["prompt"]), add_bos=True
            )[-(model.config.max_sequence_length - 1):]
            input_ids = torch.tensor([prompt_ids], dtype=torch.long, device=device)
            generated = model.generate(
                input_ids, max_new_tokens=max_new_tokens, temperature=1.0,
                top_k=1, eos_token_id=tokenizer.eos_token_id,
            )
            response = tokenizer.decode(
                generated[0, len(prompt_ids):].tolist()
            ).strip()
            expected_number = row.get("expected_number")
            if expected_number is not None:
                match = re.search(r"=\s*(-?\d+)", response)
                if match is None:
                    match = re.search(r"(?<!\w)-?\d+(?!\w)", response)
                passed = bool(match and int(match.group(1) if match.lastindex else match.group(0)) == int(expected_number))
            elif row.get("expected_any"):
                response_lower = response.casefold()
                passed = any(term.casefold() in response_lower
                             for term in row["expected_any"])
            else:
                passed = None
            results.append({
                "task": row.get("task", "other"),
                "prompt": row["prompt"],
                "response": response,
                "passed_automatic_check": passed,
            })

    by_task = {}
    for row in results:
        stats = by_task.setdefault(row["task"], {
            "passed": 0, "automatic_total": 0, "review_only": 0,
        })
        if row["passed_automatic_check"] is None:
            stats["review_only"] += 1
        else:
            stats["passed"] += int(row["passed_automatic_check"])
            stats["automatic_total"] += 1
    for stats in by_task.values():
        stats["rate"] = (stats["passed"] / stats["automatic_total"]
                         if stats["automatic_total"] else None)
    automatic_results = [row for row in results if row["passed_automatic_check"] is not None]
    total_passed = sum(row["passed_automatic_check"] for row in automatic_results)
    return {
        "checkpoint": str(checkpoint_path),
        "prompt_count": len(results),
        "automatic_check_prompt_count": len(automatic_results),
        "automatic_check_passed": total_passed,
        "automatic_check_rate": total_passed / len(automatic_results) if automatic_results else None,
        "by_task": by_task,
        "interpretation": "Smoke test only; keyword checks are not a substitute for human quality review.",
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--prompts", type=Path,
                        default=Path("loelm/real_prompt_benchmark.jsonl"))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--max-new-tokens", type=int, default=80)
    args = parser.parse_args()
    if args.max_new_tokens <= 0:
        raise SystemExit("--max-new-tokens must be positive")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested, but no CUDA-enabled GPU is available.")
    try:
        report = evaluate_prompts(args.checkpoint, args.prompts,
                                  torch.device(args.device), args.max_new_tokens)
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Prompt evaluation error: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
