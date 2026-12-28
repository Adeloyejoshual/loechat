"""Multi-turn SFT dataset preparation and validation for LoeLM V1.

Validates JSONL conversation records, rejects malformed / empty / duplicated /
unapproved / excluded-source / evaluation-contaminated records, splits at the
conversation level to prevent train/validation leakage, and writes a JSON report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from conversation_format import ASSISTANT_MARKER, USER_MARKER, format_assistant_prompt
from data_isolation import reject_evaluation_training_input, reject_experimental_training_input
from v1.config import is_excluded_source

_WS_RE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text.strip().lower())


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_eval_prompts(evaluation_dir: Path | None) -> set[str]:
    """Load normalized evaluation prompt strings for contamination checks."""
    prompts: set[str] = set()
    if evaluation_dir is None or not evaluation_dir.is_dir():
        return prompts
    for path in evaluation_dir.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict) and isinstance(row.get("prompt"), str):
                prompts.add(_norm(row["prompt"]))
    return prompts


def _extract_prompt_and_response(row: dict[str, Any]) -> tuple[list[str], str, str] | None:
    """Return (raw_user_prompts, formatted_prompt, response) for {prompt, response} or {messages}."""
    if isinstance(row.get("prompt"), str) and isinstance(row.get("response"), str):
        p, r = row["prompt"].strip(), row["response"].strip()
        if not p or not r:
            return None
        return [p], format_assistant_prompt(p), r

    messages = row.get("messages")
    if isinstance(messages, list) and len(messages) >= 2:
        if messages[-1].get("role") != "assistant":
            return None
        response = str(messages[-1].get("content", "")).strip()
        if not response:
            return None
        history_parts: list[str] = []
        raw_user_prompts: list[str] = []
        for msg in messages[:-1]:
            role = str(msg.get("role", "")).strip().lower()
            content = str(msg.get("content", "")).strip()
            if not content:
                return None
            if role == "user":
                raw_user_prompts.append(content)
                history_parts.append(f"{USER_MARKER} {content}")
            elif role == "assistant":
                history_parts.append(f"{ASSISTANT_MARKER} {content}")
            else:
                return None
        if not history_parts or not history_parts[-1].startswith(USER_MARKER):
            return None
        transcript = "\n".join(history_parts) + f"\n{ASSISTANT_MARKER}"
        return raw_user_prompts, transcript, response

    return None


def _assign_split(conversation_id: str, seed: str = "loelm-v1-sft") -> str:
    digest = hashlib.sha256(f"{seed}:{conversation_id}".encode("utf-8")).hexdigest()
    return "validation" if (int(digest[:8], 16) % 10) == 0 else "train"


def build_sft_dataset(
    *,
    input_jsonl: Path,
    output_dir: Path,
    evaluation_dir: Path | None = None,
    seed: str = "loelm-v1-sft",
) -> dict[str, Any]:
    reject_evaluation_training_input(input_jsonl, "LoeLM V1 SFT input")
    reject_experimental_training_input(input_jsonl, "LoeLM V1 SFT input")
    if not input_jsonl.is_file():
        raise FileNotFoundError(f"SFT input JSONL not found: {input_jsonl}")

    eval_prompts = _load_eval_prompts(evaluation_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    seen_pairs: set[str] = set()
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "validation": []}
    split_conv_ids: dict[str, set[str]] = {"train": set(), "validation": set()}
    rejected: Counter[str] = Counter()
    accepted_by_source: Counter[str] = Counter()

    for line_no, raw_line in enumerate(input_jsonl.read_text(encoding="utf-8").splitlines(), 1):
        if not raw_line.strip():
            continue
        try:
            row = json.loads(raw_line)
        except json.JSONDecodeError:
            rejected["invalid_json"] += 1
            continue
        if not isinstance(row, dict):
            rejected["non_object_record"] += 1
            continue

        source = str(row.get("source", "")).strip()
        rights = str(row.get("rights_review_status", "")).strip().lower()
        if not source:
            rejected["missing_source"] += 1
            continue
        if is_excluded_source(source) is not None:
            rejected["excluded_source"] += 1
            continue
        if rights != "approved":
            rejected[f"rights_not_approved:{rights or 'missing'}"] += 1
            continue

        extracted = _extract_prompt_and_response(row)
        if extracted is None:
            rejected["malformed_or_empty"] += 1
            continue
        raw_user_prompts, prompt, response = extracted

        if any(_norm(up) in eval_prompts for up in raw_user_prompts) or _norm(prompt) in eval_prompts:
            rejected["evaluation_contamination"] += 1
            continue

        pair_hash = _sha256(f"{_norm(prompt)}\n---\n{_norm(response)}")
        if pair_hash in seen_pairs:
            rejected["duplicate_record"] += 1
            continue
        seen_pairs.add(pair_hash)

        conv_id = str(row.get("conversation_id") or pair_hash).strip()
        split_name = _assign_split(conv_id, seed=seed)
        splits[split_name].append({
            "conversation_id": conv_id,
            "source": source,
            "rights_review_status": "approved",
            "prompt": prompt,
            "response": response,
        })
        split_conv_ids[split_name].add(conv_id)
        accepted_by_source[source] += 1

    leakage = split_conv_ids["train"] & split_conv_ids["validation"]
    if leakage:
        raise RuntimeError(f"Conversation-level leakage detected: {len(leakage)} shared IDs.")

    split_stats: dict[str, Any] = {}
    for split_name, rows in splits.items():
        out_path = output_dir / f"sft_{split_name}.jsonl"
        content = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        out_path.write_text(content, encoding="utf-8")
        split_stats[split_name] = {
            "path": str(out_path),
            "records": len(rows),
            "unique_conversations": len(split_conv_ids[split_name]),
            "sha256": _sha256(content),
        }

    report: dict[str, Any] = {
        "schema_version": 1,
        "pipeline": "LoeLM-V1-sft-dataset",
        "input": str(input_jsonl),
        "seed": seed,
        "leakage_check": "passed",
        "splits": split_stats,
        "accepted_by_source": dict(accepted_by_source),
        "rejected_reasons": dict(rejected),
    }
    (output_dir / "sft_dataset_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/artifacts/v1/sft_dataset"))
    parser.add_argument("--evaluation-dir", type=Path, default=LOELM_ROOT / "evaluation")
    parser.add_argument("--seed", type=str, default="loelm-v1-sft")
    args = parser.parse_args()
    print(json.dumps(build_sft_dataset(
        input_jsonl=args.input,
        output_dir=args.output_dir,
        evaluation_dir=args.evaluation_dir,
        seed=args.seed,
    ), indent=2))


if __name__ == "__main__":
    main()
