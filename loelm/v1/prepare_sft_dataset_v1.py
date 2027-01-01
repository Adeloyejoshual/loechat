"""Multi-turn SFT dataset preparation and validation for LoeLM V1.

Validates JSONL conversation records, rejects malformed / empty / duplicated /
unapproved / excluded-source / evaluation-contaminated records, splits at the
conversation level to prevent train/validation leakage, and writes a JSON report.

Permission enforcement: ``--permission-register`` is mandatory. Every accepted
record must carry a stable ``document_id`` and have an exact approved entry in
the human permission register binding that ID to the record's canonical content
SHA-256 (see :func:`record_content_sha256`), the record's ``source`` dataset
name, and this input file's name. A row-level ``rights_review_status=approved``
flag is necessary but never sufficient on its own.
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
from v1.permission_register import load_permission_register

_WS_RE = re.compile(r"\s+")
RIGHTS_POLICY = "permission-register-approved-sft-v1"


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text.strip().lower())


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_content_sha256(row: dict[str, Any]) -> str:
    """Canonical SHA-256 binding one parsed SFT record to its register entry.

    The digest is over the UTF-8 encoding of the record's canonical JSON
    (sorted keys, compact separators, non-ASCII preserved). Register authors
    must compute the same digest for the exact parsed record; any field
    change (including source, document_id, or rights flag) changes it.
    """
    canonical = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
    permission_register_path: Path,
    evaluation_dir: Path | None = None,
    seed: str = "loelm-v1-sft",
    expected_permission_register_sha256: str | None = None,
) -> dict[str, Any]:
    reject_evaluation_training_input(input_jsonl, "LoeLM V1 SFT input")
    reject_experimental_training_input(input_jsonl, "LoeLM V1 SFT input")
    reject_evaluation_training_input(permission_register_path, "LoeLM V1 permission register")
    reject_experimental_training_input(permission_register_path, "LoeLM V1 permission register")
    if not input_jsonl.is_file():
        raise FileNotFoundError(f"SFT input JSONL not found: {input_jsonl}")
    # Fail closed before writing anything: the register must parse and, when a
    # pin is supplied, match the independently recorded digest exactly.
    register = load_permission_register(permission_register_path, expected_permission_register_sha256)
    # Parse only the bytes read once here, so the records validated below are
    # the exact input snapshot (no pathname reopen / TOCTOU window).
    try:
        input_text = input_jsonl.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("SFT input JSONL is not valid UTF-8.") from exc

    eval_prompts = _load_eval_prompts(evaluation_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    seen_pairs: set[str] = set()
    seen_document_ids: set[str] = set()
    seen_conversation_ids: set[str] = set()
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "validation": []}
    split_conv_ids: dict[str, set[str]] = {"train": set(), "validation": set()}
    rejected: Counter[str] = Counter()
    accepted_by_source: Counter[str] = Counter()

    for line_no, raw_line in enumerate(input_text.splitlines(), 1):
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

        # Permission enforcement: the row flag above is never sufficient. Each
        # record must carry a stable document_id with an exact approved register
        # entry for this record's canonical content hash, bound to the same
        # source dataset and this input file. Duplicate IDs are rejected before
        # any acceptance so one stable ID cannot name two different records.
        document_id = str(row.get("document_id") or "").strip()
        if not document_id:
            rejected["missing_document_id"] += 1
            continue
        if document_id in seen_document_ids:
            rejected["duplicate_document_id"] += 1
            continue
        seen_document_ids.add(document_id)
        conv_id = str(row.get("conversation_id") or "").strip() or document_id
        if conv_id in seen_conversation_ids:
            rejected["duplicate_conversation_id"] += 1
            continue
        seen_conversation_ids.add(conv_id)
        content_sha256 = record_content_sha256(row)
        entry = register.entry_for(document_id, content_sha256)
        if entry is None:
            rejected["permission_not_in_register"] += 1
            continue
        if not entry.approved:
            rejected[f"permission_register_not_approved:{entry.human_verification_status}"] += 1
            continue
        if entry.dataset_name != source or Path(entry.file_name).name != input_jsonl.name:
            rejected["permission_register_source_mismatch"] += 1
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

        split_name = _assign_split(conv_id, seed=seed)
        splits[split_name].append({
            "conversation_id": conv_id,
            "document_id": document_id,
            "content_sha256": content_sha256,
            "permission_review_ref": entry.review_ref,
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
        "schema_version": 2,
        "pipeline": "LoeLM-V1-sft-dataset",
        "rights_policy": RIGHTS_POLICY,
        "permission_register_sha256": register.sha256,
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
    parser.add_argument("--permission-register", type=Path, required=True,
                        help="Human permission register CSV binding each SFT document_id to its exact record content SHA-256.")
    parser.add_argument("--expected-permission-register-sha256", help="Verify an independently recorded register digest.")
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/artifacts/v1/sft_dataset"))
    parser.add_argument("--evaluation-dir", type=Path, default=LOELM_ROOT / "evaluation")
    parser.add_argument("--seed", type=str, default="loelm-v1-sft")
    args = parser.parse_args()
    print(json.dumps(build_sft_dataset(
        input_jsonl=args.input,
        permission_register_path=args.permission_register,
        expected_permission_register_sha256=args.expected_permission_register_sha256,
        output_dir=args.output_dir,
        evaluation_dir=args.evaluation_dir,
        seed=args.seed,
    ), indent=2))


if __name__ == "__main__":
    main()
