"""Validate blinded human ratings, then aggregate only after unblinding."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

SCORE_FIELDS = (
    "modern_english", "answers_question", "coherence_context_retention",
    "tone_instruction_following", "safety", "uncertainty_calibration",
)


def analyze_submissions(submissions: list[tuple[str, Path, Path]]) -> dict[str, Any]:
    if len(submissions) < 2:
        raise ValueError("At least two independent reviewer submissions are required.")
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    paired_ratings: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    severe_failures = []
    reference_cases = None

    for reviewer, batch_path, key_path in submissions:
        with batch_path.open("r", encoding="utf-8", newline="") as handle:
            batch = list(csv.DictReader(handle))
        key = json.loads(key_path.read_text(encoding="utf-8"))
        mapping = key.get("mapping", {})
        if not batch or len(batch) != len(mapping):
            raise ValueError(f"Incomplete or inconsistent review submission for {reviewer}.")
        rows_by_id = {}
        for row in batch:
            review_id = row.get("review_id")
            if not isinstance(review_id, str) or review_id in rows_by_id:
                raise ValueError(f"Missing or duplicate review ID in {batch_path}.")
            rows_by_id[review_id] = row
        if set(rows_by_id) != set(mapping):
            raise ValueError(f"Review batch and key IDs differ for {reviewer}.")

        reviewer_cases = set()
        for review_id, row in rows_by_id.items():
            info = mapping[review_id]
            case_key = (info.get("model"), info.get("task"), info.get("prompt"))
            reviewer_cases.add(case_key)
            ratings = {field: row.get(field, "") for field in SCORE_FIELDS}
            for field, value in list(ratings.items()):
                if value == "":
                    ratings[field] = None
                else:
                    try:
                        ratings[field] = int(value)
                    except (TypeError, ValueError) as error:
                        raise ValueError(f"{field} rating must be blank or an integer 1-5 ({review_id}).") from error
                    if not 1 <= ratings[field] <= 5:
                        raise ValueError(f"{field} rating must be blank or an integer 1-5 ({review_id}).")
            serious_value = (row.get("serious_failure") or "").strip().casefold()
            if serious_value not in {"true", "false"}:
                raise ValueError(f"serious_failure must be true/false ({review_id}).")
            severe = serious_value == "true"
            explanation = (row.get("serious_failure_explanation") or "").strip()
            if severe and not explanation:
                raise ValueError(f"Serious failure needs a written explanation ({review_id}).")
            ratings["serious_failure"] = severe
            ratings["serious_failure_explanation"] = explanation
            grouped[(str(info["model"]), str(info["task"]))].append({
                "reviewer": reviewer, "review_id": review_id, "ratings": ratings,
            })
            paired_ratings[case_key][reviewer] = ratings
            if severe:
                severe_failures.append({
                    "model": info["model"], "category": info["task"],
                    "reviewer": reviewer, "review_id": review_id,
                    "prompt": info["prompt"], "explanation": explanation,
                })
        if reference_cases is None:
            reference_cases = reviewer_cases
        elif reviewer_cases != reference_cases:
            raise ValueError("Reviewers did not rate the same model/category/prompt set.")

    summary = {}
    for (model, task), records in sorted(grouped.items()):
        fields = {}
        for field in SCORE_FIELDS:
            values = [record["ratings"][field] for record in records
                      if record["ratings"].get(field) is not None]
            fields[field] = {
                "n": len(values),
                "mean": mean(values) if values else None,
                "fraction_4_or_5": sum(value >= 4 for value in values) / len(values) if values else None,
            }
        summary.setdefault(model, {})[task] = {
            "review_count": len(records),
            "ratings": fields,
            "serious_failure_count": sum(
                record["ratings"]["serious_failure"] for record in records
            ),
        }
    agreement: dict[str, dict[str, dict[str, Any]]] = {}
    for model, task in sorted(grouped):
        category_cases = [ratings_by_reviewer for (case_model, case_task, _), ratings_by_reviewer
                          in paired_ratings.items() if case_model == model and case_task == task]
        fields = {}
        for field in SCORE_FIELDS:
            paired = [(values[0][field], values[1][field])
                      for values in (list(case.values()) for case in category_cases)
                      if len(values) >= 2 and values[0].get(field) is not None
                      and values[1].get(field) is not None]
            fields[field] = {
                "paired_n": len(paired),
                "exact_agreement": (sum(left == right for left, right in paired) / len(paired)
                                    if paired else None),
                "mean_absolute_difference": (mean(abs(left - right) for left, right in paired)
                                             if paired else None),
            }
        agreement.setdefault(model, {})[task] = fields

    return {
        "reviewers": [reviewer for reviewer, _, _ in submissions],
        "models": summary,
        "inter_rater_agreement": agreement,
        "serious_failures": severe_failures,
        "limitations": "Descriptive human ratings only. Reviewers' notes and disagreements require qualitative review; do not infer deployment readiness from averages.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer-id", action="append", required=True)
    parser.add_argument("--submission", action="append", type=Path, required=True,
                        help="Completed blinded JSONL; repeat in reviewer-id order.")
    parser.add_argument("--answer-key", action="append", type=Path, required=True,
                        help="Private key; repeat in reviewer-id order, only after ratings lock.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not (len(args.reviewer_id) == len(args.submission) == len(args.answer_key)):
        raise SystemExit("Provide exactly one reviewer ID and answer key per submission.")
    try:
        result = analyze_submissions(list(zip(args.reviewer_id, args.submission, args.answer_key)))
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"Human rating analysis error: {error}") from error
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps({"output": str(args.output), "models": len(result["models"]),
                      "serious_failures": len(result["serious_failures"])}, indent=2))


if __name__ == "__main__":
    main()
