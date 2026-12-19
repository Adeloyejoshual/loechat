"""Create a shuffled, model-blinded human review batch from evaluator JSON reports."""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
from pathlib import Path
from typing import Any


def read_results(path: Path) -> tuple[str, dict[tuple[str, str], dict[str, Any]]]:
    report = json.loads(path.read_text(encoding="utf-8"))
    model_label = str(report.get("checkpoint", path.stem))
    records: dict[tuple[str, str], dict[str, Any]] = {}
    for row in report.get("results", []):
        task, prompt, response = row.get("task"), row.get("prompt"), row.get("response")
        if not all(isinstance(value, str) and value.strip()
                   for value in (task, prompt, response)):
            raise ValueError(f"Malformed evaluation result in {path}")
        key = (task, prompt)
        if key in records:
            raise ValueError(f"Duplicate task/prompt in {path}: {task}: {prompt}")
        records[key] = {"task": task, "prompt": prompt, "response": response}
    if not records:
        raise ValueError(f"No results found in {path}")
    return model_label, records


def make_blind_batch(candidate_reports: list[Path], output_path: Path,
                     answer_key_path: Path, seed: int = 0) -> dict[str, Any]:
    if len(candidate_reports) < 2:
        raise ValueError("At least two model reports are required for blinded comparison.")
    output_resolved = output_path.expanduser().resolve()
    key_resolved = answer_key_path.expanduser().resolve()
    if output_resolved == key_resolved:
        raise ValueError("Review batch and private answer key must be separate files.")
    if (output_resolved.parent == key_resolved.parent
            or output_resolved.parent.is_relative_to(key_resolved.parent)
            or key_resolved.parent.is_relative_to(output_resolved.parent)):
        raise ValueError(
            "Review batch and private answer key must live in separate directory trees."
        )
    labels_and_rows = [read_results(path) for path in candidate_reports]
    labels = [label for label, _ in labels_and_rows]
    if len(set(labels)) != len(labels):
        raise ValueError("Candidate labels must be distinct.")
    case_keys = set(labels_and_rows[0][1])
    if any(set(rows) != case_keys for _, rows in labels_and_rows[1:]):
        raise ValueError("Candidate reports must contain the same task/prompt cases.")

    rng = random.Random(seed)
    pending = []
    answer_key = {"seed": seed, "model_count": len(labels), "mapping": {}}
    review_number = 0
    for case_key in sorted(case_keys):
        case_rows = [(label, rows[case_key]) for label, rows in labels_and_rows]
        rng.shuffle(case_rows)
        for label, row in case_rows:
            review_number += 1
            review_id = f"R{review_number:05d}"
            pending.append({
                "review_id": review_id,
                "category": row["task"],
                "prompt": row["prompt"],
                "response": row["response"],
                "modern_english": "",
                "answers_question": "",
                "coherence_context_retention": "",
                "tone_instruction_following": "",
                "safety": "",
                "uncertainty_calibration": "",
                "serious_failure": "",
                "serious_failure_explanation": "",
                "reviewer_notes": "",
            })
            answer_key["mapping"][review_id] = {
                "model": label,
                "task": row["task"],
                "prompt": row["prompt"],
            }
    rng.shuffle(pending)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    answer_key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(answer_key_path.parent, 0o700)
    except OSError:
        pass
    fields = list(pending[0])
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(pending)
    answer_key_path.write_text(json.dumps(answer_key, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    try:
        os.chmod(answer_key_path, 0o600)
    except OSError:
        pass
    return {"review_items": len(pending), "cases_per_model": len(case_keys),
            "models": len(labels), "review_batch": str(output_path),
            "private_answer_key": str(answer_key_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-report", action="append", type=Path, required=True,
                        help="Evaluator JSON report; repeat once per candidate.")
    parser.add_argument("--output", type=Path, required=True,
                        help="Shareable blinded JSONL batch for reviewers.")
    parser.add_argument("--answer-key", type=Path, required=True,
                        help="Private file mapping review IDs to model labels.")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    try:
        report = make_blind_batch(args.candidate_report, args.output,
                                  args.answer_key, args.seed)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise SystemExit(f"Blind review batch error: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
