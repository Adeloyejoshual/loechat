"""Deterministically rebuild a seed-only experimental corpus from approved lessons."""
from __future__ import annotations
import csv, hashlib, json, re
from pathlib import Path
from collections import Counter

try:
    from .build_assistant_dataset import seed_qa_rows, seed_explanation_rows, seed_dialogue_rows, seed_reading_qa_rows
except ImportError:
    from build_assistant_dataset import seed_qa_rows, seed_explanation_rows, seed_dialogue_rows, seed_reading_qa_rows

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "corpora" / "basic_english_seed.txt"
SOURCE_RIGHTS = ROOT / "corpora" / "BASIC_ENGLISH_SEED_RIGHTS.md"
MANIFEST = ROOT / "data_sources_en_candidate.csv"
OUT = ROOT / "training_artifacts" / "recovery-v3"
EXPECTED_SOURCE_SHA256 = "3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af"
SPLIT_SEED = "loelm-seed-v3:lesson:"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lesson_is_validation(number: str) -> bool:
    """Stable 20% lesson-group split; independent of corpus ordering."""
    rank = int(hashlib.sha256(f"{SPLIT_SEED}{number}".encode()).hexdigest()[:8], 16)
    return rank % 5 == 0


def main() -> None:
    raw = SOURCE.read_bytes()
    if sha(raw) != EXPECTED_SOURCE_SHA256:
        raise SystemExit("Seed source hash mismatch; refusing to build.")
    text = raw.decode("utf-8")
    with MANIFEST.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    source = next(r for r in rows if r["document_id"] == "basic-english-seed-v1")
    if source["content_sha256"] != EXPECTED_SOURCE_SHA256 or source["rights_review_status"] != "approved" or source["permitted_use"] != "permission-granted":
        raise SystemExit("Active manifest does not match the approved exact-file Seed permission record.")

    # Split only at explicit lesson boundaries. Introductory metadata/prose stays
    # attached to lesson 1; complete lesson groups never cross partitions.
    matches = list(re.finditer(r"(?m)^LESSON (\d+):[^\n]*$", text))
    if not matches:
        raise SystemExit("No lesson boundaries found.")
    lessons = []
    for i, match in enumerate(matches):
        start = 0 if i == 0 else match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        lessons.append((match.group(1), body))

    train_parts, val_parts = [], []
    train_rows, val_rows = [], []
    for number, body in lessons:
        is_val = lesson_is_validation(number)
        (val_parts if is_val else train_parts).append(body)
        local_source = dict(source)
        local_source["document_id"] = f"{source['document_id']}:lesson-{number}"
        built = (seed_qa_rows(body, local_source) + seed_explanation_rows(body, local_source)
                 + seed_dialogue_rows(body, local_source) + seed_reading_qa_rows(body, local_source))
        for row in built:
            row["source_record_id"] = f"lesson-{number}:{row['source_record_id']}"
            row["split_group"] = f"lesson-{number}"
            (val_rows if is_val else train_rows).append(row)

    # Deterministic exact pair dedup within and across splits is fail-closed.
    norm = lambda value: " ".join(value.casefold().split())
    seen = set()
    for row in train_rows + val_rows:
        key = (norm(row["prompt"]), norm(row["response"]))
        if key in seen:
            raise SystemExit(f"Exact normalized prompt/response leakage or duplicate: {row['source_record_id']}")
        seen.add(key)
    if not train_rows or not val_rows or not train_parts or not val_parts:
        raise SystemExit("Both lesson-level partitions must contain text and structured examples.")

    OUT.mkdir(parents=True, exist_ok=True)
    outputs = {
        "pretrain_train.txt": "\n\n".join(train_parts) + "\n",
        "pretrain_validation.txt": "\n\n".join(val_parts) + "\n",
        "sft_train.jsonl": "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in train_rows),
        "sft_validation.jsonl": "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in val_rows),
    }
    for name, content in outputs.items():
        (OUT / name).write_text(content, encoding="utf-8")
    # Keep only the exact authorized source row as the run manifest. The source
    # text itself is copied byte-for-byte, not edited or reclassified.
    with (OUT / "source_manifest.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(source.keys()), lineterminator="\n")
        writer.writeheader(); writer.writerow(source)
    metadata = {
        "artifact_version": "recovery-v3-seed-only",
        "language": "en",
        "source_path": str(SOURCE.relative_to(ROOT.parent)),
        "source_sha256": EXPECTED_SOURCE_SHA256,
        "rights_record_path": str(SOURCE_RIGHTS.relative_to(ROOT.parent)),
        "active_manifest_sha256": sha(MANIFEST.read_bytes()),
        "source_manifest_sha256": sha((OUT / "source_manifest.csv").read_bytes()),
        "source_document_id": source["document_id"],
        "source_license": source["license"],
        "permitted_use": source["permitted_use"],
        "attribution_required": source["attribution_required"],
        "attribution": "Adeloye Joshua Damilare",
        "split_policy": "deterministic lesson-group SHA-256 modulo-5; seed string loelm-seed-v3:lesson:<lesson-number>; validation lessons withheld from training and tokenizer fit",
        "split_seed": SPLIT_SEED,
        "validation_lessons": [n for n, _ in lessons if lesson_is_validation(n)],
        "training_lessons": [n for n, _ in lessons if not lesson_is_validation(n)],
        "source_lessons": len(lessons),
        "source_words": len(text.split()),
        "sft_rows": len(train_rows) + len(val_rows),
        "sft_train_rows": len(train_rows),
        "sft_validation_rows": len(val_rows),
        "sft_train_tasks": dict(Counter(r["task"] for r in train_rows)),
        "sft_validation_tasks": dict(Counter(r["task"] for r in val_rows)),
        "excluded_sources": ["Taskmaster", "SGD", "BYU Chit-Chat", "MultiWOZ", "Open Yap 1K", "otoSpeech", "Basic English Extension", "all candidate-only/pending sources"],
        "artifacts": {name: {"path": str(OUT / name), "sha256": sha(content.encode("utf-8")), "bytes": len(content.encode("utf-8"))} for name, content in outputs.items()},
        "validation_scope": "held-out lessons from the same first-party source file; not source-family-independent and not independent conversational evaluation",
        "seed_tokenizer_fit_scope": "pretrain_train.txt only; no validation text, test prompts, or evaluation files",
    }
    (OUT / "build_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
