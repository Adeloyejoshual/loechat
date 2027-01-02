"""Milestone 55B R3 experiment: standard vs merge-adjacent preparation.

Builds each committed source twice into temporary directories -- once with
the canonical standard preparation and once with the opt-in merge-adjacent
experiment (``build_dataset(..., merge_adjacent=True)``) -- and compares
record counts, recovered dialogue, length distributions, duplicates, and
split leakage. Inputs are the committed manifests/registers/payloads,
read-only; outputs are the deterministic JSON + Markdown comparison
report. The canonical prepared dataset is never replaced: experimental
reports carry a distinct pipeline name and are rejected by
``v1.prepared_inputs.verified_splits``.

No training, no tokenizer fitting, no corpus modification.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

_V1_DIR = Path(__file__).resolve().parent
_LOELM_ROOT = _V1_DIR.parent
_REPO_ROOT = _LOELM_ROOT.parent
import sys  # noqa: E402

if str(_LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(_LOELM_ROOT))

from v1.audit_corpus_quality import SOURCES  # noqa: E402
from v1.prepare_dataset_v1 import (  # noqa: E402
    PREPARATION_VARIANT_MERGE_ADJACENT,
    build_dataset,
    is_low_quality_document,
    normalize_for_hash,
    sha256_text,
)

_BLOCK_RE = re.compile(r"\n{2,}")
_SPLIT_NAMES = ("train", "validation", "test")


def _load_payload_blocks(payload_dir: Path) -> list[list[str]]:
    """Per-file paragraph blocks, split exactly as the builder splits them."""
    files = []
    for path in sorted(payload_dir.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        files.append([b.strip() for b in _BLOCK_RE.split(text) if b.strip()])
    return files


def _length_distribution(word_counts: list[int]) -> dict[str, Any]:
    if not word_counts:
        return {"records": 0, "mean_words": 0.0, "median_words": 0.0, "p90_words": 0, "max_words": 0}
    ordered = sorted(word_counts)
    p90 = ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)]
    return {
        "records": len(ordered),
        "mean_words": round(sum(ordered) / len(ordered), 2),
        "median_words": round(float(statistics.median(ordered)), 2),
        "p90_words": p90,
        "max_words": ordered[-1],
    }


def _split_records(out_dir: Path, split: str) -> list[str]:
    content = (out_dir / f"{split}.txt").read_text(encoding="utf-8").strip()
    return content.split("\n\n") if content else []


def _standard_measurements(out_dir: Path, report: dict[str, Any]) -> dict[str, Any]:
    records_by_split: dict[str, list[str]] = {}
    hashes_by_split: dict[str, set[str]] = {}
    word_counts: list[int] = []
    for split in _SPLIT_NAMES:
        records = _split_records(out_dir, split)
        records_by_split[split] = records
        hashes_by_split[split] = {sha256_text(normalize_for_hash(r)) for r in records}
        word_counts.extend(len(r.split()) for r in records)
    all_hashes = set().union(*hashes_by_split.values()) if hashes_by_split else set()
    total_records = sum(len(r) for r in records_by_split.values())
    recount = {
        "unique_normalized_records": len(all_hashes),
        "duplicate_records_within_output": total_records - len(all_hashes),
        "cross_split_hash_overlap": (
            len(hashes_by_split["train"] & hashes_by_split["validation"])
            + len(hashes_by_split["train"] & hashes_by_split["test"])
            + len(hashes_by_split["validation"] & hashes_by_split["test"])),
    }
    return {
        "records_by_split": {s: len(records_by_split[s]) for s in _SPLIT_NAMES},
        "source_documents_by_split": {s: report["splits"][s]["source_documents"] for s in _SPLIT_NAMES},
        "words_by_split": {s: report["splits"][s]["words"] for s in _SPLIT_NAMES},
        "total_records": total_records,
        "total_words": sum(report["splits"][s]["words"] for s in _SPLIT_NAMES),
        "duplicate_rejections": report["rejected_reasons"].get("duplicate_document", 0),
        "length_distribution": _length_distribution(word_counts),
        "leakage_recount": recount,
        "_word_counts": word_counts,
    }


def _merge_measurements(out_dir: Path, report: dict[str, Any]) -> dict[str, Any]:
    provenance = json.loads((out_dir / "merge_adjacent_provenance.json").read_text(encoding="utf-8"))
    records = provenance["records"]
    splits_per_doc: dict[str, set[str]] = defaultdict(set)
    words_by_split: dict[str, list[int]] = defaultdict(list)
    for rec in records:
        splits_per_doc[rec["source_doc_id"]].add(rec["split"])
        words_by_split[rec["split"]].append(rec["words"])
    group_hashes = [r["group_normalized_sha256"] for r in records]
    return {
        "records_by_split": {s: report["splits"][s]["documents"] for s in _SPLIT_NAMES},
        "source_documents_by_split": {s: report["splits"][s]["source_documents"] for s in _SPLIT_NAMES},
        "words_by_split": {s: report["splits"][s]["words"] for s in _SPLIT_NAMES},
        "total_records": sum(report["splits"][s]["documents"] for s in _SPLIT_NAMES),
        "total_words": sum(report["splits"][s]["words"] for s in _SPLIT_NAMES),
        "grouping": dict(report["merge_adjacent_experiment"]),
        "length_distribution": _length_distribution([r["words"] for r in records]),
        "leakage_recount": {
            "source_documents_in_multiple_splits": sum(1 for v in splits_per_doc.values() if len(v) > 1),
            "duplicate_group_hashes_within_output": len(group_hashes) - len(set(group_hashes)),
        },
        "provenance_records": len(records),
        "_word_counts": [r["words"] for r in records],
    }


def _source_block(repo_root: Path, source: dict[str, str], tmp: Path) -> dict[str, Any]:
    source_dir = repo_root / source["dir"]
    manifest = source_dir / "source_manifest.csv"
    register = source_dir / "permission_register.csv"
    payload_dir = source_dir / "payloads"

    files_blocks = _load_payload_blocks(payload_dir)
    all_blocks = [b for blocks in files_blocks for b in blocks]
    rejected = [b for b in all_blocks if is_low_quality_document(b) is not None]
    payload_stats = {
        "files": len(files_blocks),
        "paragraphs": len(all_blocks),
        "words": sum(len(b.split()) for b in all_blocks),
        "paragraphs_rejected_by_filter_alone": len(rejected),
        "rejected_starting_with_quote": sum(
            1 for b in rejected if b.lstrip().startswith(("\u201c", '"'))),
    }

    std_out = tmp / f"standard-{source['key']}"
    std_report = build_dataset(manifest_path=manifest, payload_dir=payload_dir,
                               output_dir=std_out, permission_register_path=register)
    standard = _standard_measurements(std_out, std_report)

    committed = json.loads((source_dir / "rebuild_report.json").read_text(encoding="utf-8"))
    matches_committed = (
        all(std_report["splits"][s]["sha256"] == committed["splits"][s]["sha256"] for s in _SPLIT_NAMES)
        and std_report["manifest_sha256"] == committed["manifest_sha256"]
        and std_report["permission_register_sha256"] == committed["permission_register_sha256"])

    mrg_out = tmp / f"merge-{source['key']}"
    mrg_report = build_dataset(manifest_path=manifest, payload_dir=payload_dir,
                               output_dir=mrg_out, permission_register_path=register,
                               merge_adjacent=True)
    merge = _merge_measurements(mrg_out, mrg_report)

    stats = merge["grouping"]
    accounted = (stats["paragraphs_in_emitted_groups"]
                 + stats["paragraphs_in_duplicate_rejected_groups"]
                 + stats["paragraphs_dropped_tail"])
    return {
        "source": source["key"],
        "label": source["label"],
        "payload": payload_stats,
        "standard": standard,
        "merge_adjacent": merge,
        "standard_matches_committed_rebuild": matches_committed,
        "merge_paragraph_accounting": {
            "accounted_paragraphs": accounted,
            "payload_paragraphs": payload_stats["paragraphs"],
            "reconciles": accounted == payload_stats["paragraphs"],
        },
        "builder_leakage_checks": {
            "standard": std_report["leakage_check"],
            "merge_adjacent": mrg_report["leakage_check"],
        },
    }


def run_experiment(repo_root: Path) -> dict[str, Any]:
    blocks: dict[str, dict[str, Any]] = {}
    combined_std_words: list[int] = []
    combined_mrg_words: list[int] = []
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        for source in SOURCES:
            block = _source_block(repo_root, source, tmp)
            combined_std_words.extend(block["standard"].pop("_word_counts"))
            combined_mrg_words.extend(block["merge_adjacent"].pop("_word_counts"))
            blocks[source["key"]] = block
    combined = {
        "payload_paragraphs": sum(b["payload"]["paragraphs"] for b in blocks.values()),
        "standard_records": sum(b["standard"]["total_records"] for b in blocks.values()),
        "merge_adjacent_records": sum(b["merge_adjacent"]["total_records"] for b in blocks.values()),
        "standard_length_distribution": _length_distribution(combined_std_words),
        "merge_adjacent_length_distribution": _length_distribution(combined_mrg_words),
        "paragraphs_recovered_below_filter": sum(
            b["merge_adjacent"]["grouping"]["paragraphs_recovered_below_filter"] for b in blocks.values()),
        "paragraphs_recovered_starting_with_quote": sum(
            b["merge_adjacent"]["grouping"]["paragraphs_recovered_starting_with_quote"]
            for b in blocks.values()),
        "words_in_recovered_paragraphs": sum(
            b["merge_adjacent"]["grouping"]["words_in_recovered_paragraphs"] for b in blocks.values()),
        "paragraphs_dropped_tail": sum(
            b["merge_adjacent"]["grouping"]["paragraphs_dropped_tail"] for b in blocks.values()),
    }
    return {
        "experiment": "milestone-55b-r3-merge-adjacent-preparation",
        "variant": PREPARATION_VARIANT_MERGE_ADJACENT,
        "sources": blocks,
        "combined": combined,
        "scope_confirmations": {
            "training_performed": False,
            "tokenizer_fitted": False,
            "thresholds_changed": False,
            "canonical_preparation_replaced": False,
            "corpus_records_modified": False,
            "experiment_is_default": False,
        },
    }


def _fmt(value: Any) -> str:
    return f"{value:,}" if isinstance(value, int) else str(value)


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Milestone 55B — Merge-Adjacent Preparation Experiment (R3)")
    lines.append("")
    lines.append("**Status: experiment only, default OFF.** Merge-adjacent grouping is an")
    lines.append("opt-in preparation variant; the canonical standard preparation is unchanged")
    lines.append("and remains the only prepared dataset. Experimental reports use the pipeline")
    lines.append("name `LoeLM-V1-dataset-merge-adjacent-experiment`, which")
    lines.append("`v1.prepared_inputs.verified_splits` rejects, so experimental output cannot")
    lines.append("be consumed as training input. Thresholds are unchanged; groups never span")
    lines.append("source files; splits remain assigned per source document. Decision record:")
    lines.append("R1 (U+2060) DEFERRED — see `NORMALIZATION_POLICY.md`; R2 (blockquote) closed")
    lines.append("as misdiagnosed in Milestone 55A, extractor unchanged. Reproduce with")
    lines.append("`python loelm/v1/run_preparation_experiment_55b.py`.")
    lines.append("")
    for key, block in report["sources"].items():
        std, mrg = block["standard"], block["merge_adjacent"]
        lines.append(f"## {block['label']}")
        lines.append("")
        lines.append(f"Payload: {_fmt(block['payload']['files'])} files, "
                     f"{_fmt(block['payload']['paragraphs'])} paragraphs, "
                     f"{_fmt(block['payload']['words'])} words. Standard fresh build matches the "
                     f"committed rebuild report: **{block['standard_matches_committed_rebuild']}**.")
        lines.append("")
        lines.append("| metric | standard (canonical) | merge-adjacent (experiment) |")
        lines.append("| --- | --- | --- |")
        for split in _SPLIT_NAMES:
            lines.append(f"| records — {split} | {_fmt(std['records_by_split'][split])} "
                         f"| {_fmt(mrg['records_by_split'][split])} |")
        lines.append(f"| records — total | {_fmt(std['total_records'])} | {_fmt(mrg['total_records'])} |")
        lines.append(f"| words — total | {_fmt(std['total_words'])} | {_fmt(mrg['total_words'])} |")
        lines.append(f"| words/record — median | {std['length_distribution']['median_words']} "
                     f"| {mrg['length_distribution']['median_words']} |")
        lines.append(f"| words/record — p90 | {_fmt(std['length_distribution']['p90_words'])} "
                     f"| {_fmt(mrg['length_distribution']['p90_words'])} |")
        lines.append(f"| words/record — max | {_fmt(std['length_distribution']['max_words'])} "
                     f"| {_fmt(mrg['length_distribution']['max_words'])} |")
        lines.append(f"| duplicate rejections (builder) | {_fmt(std['duplicate_rejections'])} "
                     f"| {_fmt(mrg['grouping']['groups_rejected_duplicate'])} groups |")
        lines.append(f"| paragraphs recovered below filter | — "
                     f"| {_fmt(mrg['grouping']['paragraphs_recovered_below_filter'])} "
                     f"({_fmt(mrg['grouping']['paragraphs_recovered_starting_with_quote'])} quote-starting, "
                     f"{_fmt(mrg['grouping']['words_in_recovered_paragraphs'])} words) |")
        lines.append(f"| dropped tail paragraphs | — | {_fmt(mrg['grouping']['paragraphs_dropped_tail'])} "
                     f"({_fmt(mrg['grouping']['words_dropped_tail'])} words) |")
        lines.append("")
        lines.append(f"Dialogue context: the filter alone rejects "
                     f"{_fmt(block['payload']['paragraphs_rejected_by_filter_alone'])} payload paragraphs, "
                     f"{_fmt(block['payload']['rejected_starting_with_quote'])} of them quote-starting. "
                     f"Paragraph accounting (merge): {_fmt(block['merge_paragraph_accounting']['accounted_paragraphs'])} "
                     f"of {_fmt(block['merge_paragraph_accounting']['payload_paragraphs'])} accounted "
                     f"(reconciles: {block['merge_paragraph_accounting']['reconciles']}). "
                     f"Leakage: builder checks {block['builder_leakage_checks']['standard']} / "
                     f"{block['builder_leakage_checks']['merge_adjacent']}; standard recount cross-split "
                     f"hash overlap {std['leakage_recount']['cross_split_hash_overlap']}, duplicate records in "
                     f"output {std['leakage_recount']['duplicate_records_within_output']}; merge provenance "
                     f"source documents in multiple splits "
                     f"{mrg['leakage_recount']['source_documents_in_multiple_splits']}, duplicate group hashes "
                     f"{mrg['leakage_recount']['duplicate_group_hashes_within_output']}.")
        lines.append("")
    comb = report["combined"]
    lines.append("## Combined")
    lines.append("")
    lines.append(f"- Payload paragraphs: {_fmt(comb['payload_paragraphs'])}")
    lines.append(f"- Records: standard {_fmt(comb['standard_records'])} vs merge-adjacent "
                 f"{_fmt(comb['merge_adjacent_records'])}")
    lines.append(f"- Recovered below-filter paragraphs: {_fmt(comb['paragraphs_recovered_below_filter'])} "
                 f"({_fmt(comb['paragraphs_recovered_starting_with_quote'])} quote-starting, "
                 f"{_fmt(comb['words_in_recovered_paragraphs'])} words); dropped tail: "
                 f"{_fmt(comb['paragraphs_dropped_tail'])}")
    lines.append(f"- Median words/record: standard {comb['standard_length_distribution']['median_words']} "
                 f"vs merge-adjacent {comb['merge_adjacent_length_distribution']['median_words']}; "
                 f"max: {_fmt(comb['standard_length_distribution']['max_words'])} vs "
                 f"{_fmt(comb['merge_adjacent_length_distribution']['max_words'])}")
    lines.append("")
    lines.append("## Interpretation")
    lines.append("")
    lines.append("- Grouping recovers short dialogue **in context** without relaxing any")
    lines.append("  threshold: every emitted group passes the canonical filter as joined text.")
    lines.append("- Word totals are essentially preserved (only dropped tails and duplicate")
    lines.append("  groups differ); what changes is record segmentation, hence length")
    lines.append("  distribution and per-record token-boundary contexts.")
    lines.append("- Split integrity is unchanged by construction (file-level assignment) and")
    lines.append("  verified by builder checks plus the provenance recount above.")
    lines.append("- Recommendation: keep merge-adjacent default-OFF. Revisit only with an")
    lines.append("  explicit human decision, ideally alongside any future R1 generation.")
    lines.append("")
    lines.append("Scope confirmations: no training; no tokenizer fitting; thresholds unchanged;")
    lines.append("canonical preparation not replaced; no corpus records modified; experiment is")
    lines.append("not the default. Protected checkpoints, frozen evaluation, and the controls")
    lines.append("fixture are untouched.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=_REPO_ROOT)
    parser.add_argument("--json-output", type=Path, default=_V1_DIR / "preparation_experiment_55b.json")
    parser.add_argument("--md-output", type=Path, default=_V1_DIR / "PREPARATION_EXPERIMENT_55B.md")
    args = parser.parse_args(argv)
    report = run_experiment(args.repo_root)
    args.json_output.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                                encoding="utf-8")
    args.md_output.write_text(render_markdown(report), encoding="utf-8")
    print(f"Wrote {args.json_output}")
    print(f"Wrote {args.md_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
