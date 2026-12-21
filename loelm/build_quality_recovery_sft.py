"""Filter the pinned CC BY 4.0 Taskmaster splits for byte-token LoeLM SFT.

Only approved source rows are copied. Conversation IDs are split upstream by
prepare_modern_corpus; this tool never reads evaluation prompts and writes only
under an explicitly chosen experimental output directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_rows(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {path}:{line_number}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"Expected JSON object in {path}:{line_number}")
        rows.append(row)
    if not rows:
        raise ValueError(f"No rows found in {path}")
    return rows


def prepare_split(source: Path, output: Path, max_response_bytes: int) -> dict:
    rows = read_rows(source)
    selected, rejected = [], Counter()
    for row in rows:
        if row.get("source") != "google-taskmaster" or row.get("license") != "CC-BY-4.0":
            rejected["not-approved-taskmaster-source"] += 1
            continue
        prompt, response = row.get("prompt"), row.get("response")
        if not isinstance(prompt, str) or not prompt.strip() or not isinstance(response, str) or not response.strip():
            rejected["invalid-text"] += 1
            continue
        response_bytes = len(response.strip().encode("utf-8"))
        if response_bytes < 8:
            rejected["response-too-short"] += 1
            continue
        if response_bytes > max_response_bytes:
            rejected["response-exceeds-supervision-budget"] += 1
            continue
        clean = {key: value for key, value in row.items() if key != "_encoded"}
        clean["response"] = response.strip()
        selected.append(clean)

    if not selected:
        raise ValueError(f"No eligible rows remain from {source}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in selected), encoding="utf-8")
    return {
        "source_path": str(source),
        "source_sha256": sha256_file(source),
        "output_path": str(output),
        "output_sha256": sha256_file(output),
        "source_rows": len(rows),
        "selected_rows": len(selected),
        "rejected_rows": dict(rejected),
        "source_domains": dict(Counter(row.get("category", "unknown") for row in selected)),
        "response_utf8_bytes": {
            "min": min(len(row["response"].encode("utf-8")) for row in selected),
            "max": max(len(row["response"].encode("utf-8")) for row in selected),
            "mean": round(sum(len(row["response"].encode("utf-8")) for row in selected) / len(selected), 2),
        },
        "license": "CC BY 4.0; attribution and source-family split retained in each row",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path("loelm/data/dialogue-quality-v1"))
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/experimental_runs/quality-recovery-v1/data"))
    parser.add_argument("--max-response-bytes", type=int, default=100)
    args = parser.parse_args()
    if args.max_response_bytes < 8:
        raise SystemExit("--max-response-bytes must be at least 8")
    results = {}
    for split in ("train", "val", "test"):
        results[split] = prepare_split(args.source_dir / f"{split}.jsonl", args.output_dir / f"{split}.jsonl", args.max_response_bytes)
    report = {
        "experiment": "loelm-quality-recovery-v1",
        "source_corpus_manifest": "loelm/data/modern/manifest.json",
        "split_policy": "upstream Taskmaster conversation_id SHA-256 splits; filtered by source=google-taskmaster and license=CC-BY-4.0",
        "max_response_bytes": args.max_response_bytes,
        "splits": results,
        "limitations": [
            "Taskmaster is primarily task-oriented dialogue, not broad open-domain conversation.",
            "The existing byte-token checkpoint context is 128 tokens; answers exceeding the supervision limit are excluded rather than clipped.",
            "This filter does not establish semantic quality or remove every possible annotation artifact."
        ]
    }
    report_path = args.output_dir / "source_manifest.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
