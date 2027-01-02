"""Milestone 55A analysis: measurements for the data-quality remediation
DESIGN report (no pipeline changes).

Investigates three audit weaknesses with reproducible measurements:
 1. U+2060 word-joiner handling (retain / remove / context-aware policies),
    including encode-length effects under the existing legacy tokenizer
    (analysis only -- nothing is fitted).
 2. Nested-<p> blockquote extraction (current extractor vs ground-truth
    <p>-span segmentation from the pinned archives; mega-paragraph
    provenance).
 3. Short-paragraph quality filtering losses and simulated safer variants
    (relaxed thresholds / merge-adjacent grouping / dialogue retention),
    using the builder's actual `is_low_quality_document` implementation.

This script changes nothing in the corpus pipeline: it writes only its
JSON measurements file whose figures feed DATA_QUALITY_REMEDIATION_DESIGN.md.
Proposed variants live here as simulations; implementing any of them is a
separate, human-approved milestone (55B) requiring new pinned generations.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_V1_DIR = Path(__file__).resolve().parent
_LOELM_ROOT = _V1_DIR.parent
if str(_LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(_LOELM_ROOT))

from v1.audit_corpus_quality import SOURCES, _load_source_paragraphs  # noqa: E402
from v1.acquire_pride_and_prejudice import extract_paragraphs as current_extract  # noqa: E402
from v1.prepare_dataset_v1 import is_low_quality_document  # noqa: E402

WORD_JOINER = "⁠"
_ARCHIVES = {
    "pride_and_prejudice": ("standardebooks/jane-austen_pride-and-prejudice",
                            "91ffbebc833e7e4d06730afbb81a6024dc92e7cc",
                            "4960ccb39fe118511108f44a64577b467736f7cc1698f61e6f8e84a1601f05c2"),
    "huckleberry_finn": ("standardebooks/mark-twain_the-adventures-of-huckleberry-finn",
                         "bc5d473a5c0b7191279372c6ea87ed1a4501389c",
                         "7f070b767469cdfce61d331e095c985cfc3a6f3644d14687f740715325541a42"),
}
LEGACY_TOKENIZER = "loelm/training_artifacts/recovery-v3/tokenizer-512.json"


# ---------------------------------------------------------------- policies
_PUNCT_AFTER = set("—–-\"“”'’.,;:!?%…)")


def classify_joiner_contexts(text: str) -> Counter:
    """Classify each U+2060 by the character that follows it."""
    counts: Counter = Counter()
    for i, char in enumerate(text):
        if char != WORD_JOINER:
            continue
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if nxt == "":
            counts["end_of_text"] += 1
        elif nxt == "—":
            counts["before_em_dash"] += 1
        elif nxt == "–":
            counts["before_en_dash"] += 1
        elif nxt.isalnum():
            counts["before_alphanumeric"] += 1
        elif nxt.isspace():
            counts["before_space"] += 1
        elif nxt in _PUNCT_AFTER:
            counts["before_other_punctuation"] += 1
        else:
            counts["before_other"] += 1
    return counts


def apply_joiner_policy(text: str, policy: str) -> str:
    """retain | remove | context_aware (remove unless before an alphanumeric)."""
    if policy == "retain":
        return text
    if policy == "remove":
        return text.replace(WORD_JOINER, "")
    if policy == "context_aware":
        return "".join(
            char for i, char in enumerate(text)
            if not (char == WORD_JOINER and not (i + 1 < len(text) and text[i + 1].isalnum())))
    raise ValueError(f"unknown policy {policy!r}")


def tokenizer_encode_counts(paragraphs: list[str], tokenizer_path: Path) -> dict[str, Any]:
    """Encode joiner-bearing paragraphs under each policy with the EXISTING
    legacy tokenizer (never fitted here). Indicative only."""
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    affected = [p for p in paragraphs if WORD_JOINER in p]
    result: dict[str, Any] = {"paragraphs_with_joiner": len(affected)}
    totals: dict[str, int] = {}
    changed: dict[str, int] = {}
    for policy in ("retain", "remove", "context_aware"):
        total = 0
        diff = 0
        for para in affected:
            transformed = apply_joiner_policy(para, policy)
            n = len(tokenizer.encode(transformed).ids)
            total += n
            if policy not in ("retain",) and transformed != para:
                diff += 1
        totals[policy] = total
        changed[policy] = diff
    result["token_totals"] = totals
    result["paragraphs_changed_vs_retain"] = changed
    if totals.get("retain"):
        result["remove_delta_pct"] = round(100 * (totals["remove"] - totals["retain"]) / totals["retain"], 3)
        result["context_aware_delta_pct"] = round(
            100 * (totals["context_aware"] - totals["retain"]) / totals["retain"], 3)
    return result


# ------------------------------------------------- reference <p>-span ground truth
_P_SPAN_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def reference_p_span_paragraphs(xhtml_text: str) -> list[str]:
    """Ground-truth paragraph segmentation: one paragraph per source <p> span.

    Tags are removed (not replaced with spaces) to mirror the current
    HTMLParser extractor's data-concatenation joining semantics.
    """
    out: list[str] = []
    for span in _P_SPAN_RE.findall(xhtml_text):
        text = " ".join(_TAG_RE.sub("", span).split())
        if text:
            out.append(text)
    return out


def blockquote_measurement(archive_bytes: bytes, source_key: str) -> dict[str, Any]:
    repo, commit, archive_sha = _ARCHIVES[source_key]
    digest = hashlib.sha256(archive_bytes).hexdigest()
    if digest != archive_sha:
        raise ValueError(f"{source_key}: archive SHA-256 {digest} != pinned {archive_sha}")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        chapters = []
        for name in archive.namelist():
            match = re.search(r"(?:^|/)chapter-(\d+)\.xhtml$", name)
            if match:
                chapters.append((int(match.group(1)), name))
        current_total = reference_total = 0
        segmentation_identical = True
        mega = []
        for number, name in sorted(chapters):
            xhtml = archive.read(name).decode("utf-8")
            current = current_extract(xhtml)
            reference = reference_p_span_paragraphs(xhtml)
            current_total += len(current)
            reference_total += len(reference)
            if current != reference:
                segmentation_identical = False
            for i, para in enumerate(current):
                if len(para.split()) > 1000:
                    contained = [r for r in reference if r[:60] and r[:60] in para]
                    mega.append({"file": f"chapter-{number:02d}.txt", "current_paragraph_index": i,
                                 "words": len(para.split()),
                                 "source_p_spans_contained": len(contained),
                                 "single_source_p": len(contained) == 1})
    return {
        "repo": repo, "commit": commit, "archive_sha256_actual": digest,
        "chapters": len(chapters),
        "paragraphs_current_extractor": current_total,
        "paragraphs_reference_p_spans": reference_total,
        "paragraph_segmentation_identical": segmentation_identical,
        "mega_paragraphs_over_1000_words_current": mega,
    }


# ------------------------------------------------------------ filter study
def _reason_family(reason: str | None) -> str:
    return reason.split("(")[0] if reason else "accepted"


def simulate_merge_adjacent(paras_by_file: dict[str, list[str]]) -> dict[str, Any]:
    """Variant B simulation: greedily group consecutive paragraphs within a
    chapter until the group passes the CURRENT filter; leftover tails drop."""
    groups = recovered_paras = recovered_words = dropped_paras = 0
    for file_name in sorted(paras_by_file):
        buffer: list[str] = []
        for para in paras_by_file[file_name]:
            buffer.append(para)
            joined = "\n\n".join(buffer)
            if is_low_quality_document(joined) is None:
                groups += 1
                recovered_paras += len(buffer)
                recovered_words += sum(len(p.split()) for p in buffer)
                buffer = []
        dropped_paras += len(buffer)
    return {"groups_passing_current_filter": groups, "paragraphs_recovered": recovered_paras,
            "words_recovered": recovered_words, "paragraphs_dropped_tail": dropped_paras}


def filter_study(items_by_source: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for key, items in items_by_source.items():
        reasons = Counter()
        rejected = []
        for item in items:
            reason = is_low_quality_document(item["text"])
            reasons[_reason_family(reason)] += 1
            if reason:
                rejected.append(item)
        rej_words = [len(i["text"].split()) for i in rejected]
        rej_starts_quote = sum(1 for i in rejected if i["text"].lstrip().startswith(("“", '"')))
        normalized_all = Counter(i["normalized"] for i in items)
        rej_unique = sum(1 for i in rejected if normalized_all[i["normalized"]] == 1)
        # Variant A: relaxed length thresholds only (other checks unchanged).
        variant_a_kept = sum(
            1 for i in rejected
            if is_low_quality_document(i["text"], min_chars=30, min_words=5) is None)
        # Variant B: merge-adjacent grouping within chapters.
        by_file: dict[str, list[str]] = defaultdict(list)
        for item in items:
            by_file[item["file"]].append(item["text"])
        variant_b = simulate_merge_adjacent(dict(by_file))
        # Joiner/non-printable interaction: length-passing paras rejected only
        # for non-printable ratio, and whether joiner removal would pass them.
        nonprint_blocked = [i for i in rejected if _reason_family(is_low_quality_document(i["text"])) == "high_non_printable_ratio"]
        nonprint_saved = sum(
            1 for i in nonprint_blocked
            if is_low_quality_document(apply_joiner_policy(i["text"], "remove")) is None)
        report[key] = {
            "paragraphs": len(items),
            "accepted_current": len(items) - len(rejected),
            "rejected_current": len(rejected),
            "rejection_reasons": dict(sorted(reasons.items())),
            "rejected_words_mean": round(sum(rej_words) / len(rej_words), 2) if rej_words else 0.0,
            "rejected_under_5_words": sum(1 for w in rej_words if w < 5),
            "rejected_starting_with_quote": rej_starts_quote,
            "rejected_unique_normalized": rej_unique,
            "variant_a_relaxed_30ch_5w_additional_kept": variant_a_kept,
            "variant_b_merge_adjacent": variant_b,
            "non_printable_rejected": len(nonprint_blocked),
            "non_printable_saved_if_joiners_removed": nonprint_saved,
            "rejected_examples": [
                {"file": i["file"], "paragraph_index": i["paragraph_index"],
                 "words": len(i["text"].split()), "preview": i["text"][:80]} for i in rejected[:5]],
        }
    return report


def build_analysis(root: Path, archives: dict[str, Path]) -> dict[str, Any]:
    root = root.resolve()
    items_by_source: dict[str, list[dict[str, Any]]] = {}
    joiner: dict[str, Any] = {}
    tokenizer_path = root / LEGACY_TOKENIZER
    for source in SOURCES:
        items = _load_source_paragraphs(root, source)
        items_by_source[source["key"]] = items
        contexts: Counter = Counter()
        for item in items:
            contexts.update(classify_joiner_contexts(item["text"]))
        texts = [i["text"] for i in items]
        entry: dict[str, Any] = {
            "total_joiners": sum(contexts.values()),
            "paragraphs_with_joiner": sum(1 for t in texts if WORD_JOINER in t),
            "context_following_char": dict(sorted(contexts.items())),
        }
        if tokenizer_path.is_file():
            entry["legacy_tokenizer_encode"] = {
                "tokenizer": LEGACY_TOKENIZER,
                "vocab_note": "existing legacy 512-vocab tokenizer; analysis only, nothing fitted",
                **tokenizer_encode_counts(texts, tokenizer_path),
            }
        joiner[source["key"]] = entry
    blockquotes = {
        key: blockquote_measurement(path.read_bytes(), key) for key, path in archives.items()
    }
    return {
        "analysis": "milestone-55a-data-quality-investigation",
        "generated_by": "loelm/v1/analyze_data_quality.py",
        "word_joiner": joiner,
        "blockquote_extraction": blockquotes,
        "short_paragraph_filter": filter_study(items_by_source),
        "scope_confirmations": {
            "training_performed": False, "tokenizer_fitted": False,
            "pipeline_changed": False, "corpus_records_modified": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=_V1_DIR / "data_quality_analysis_55a.json")
    parser.add_argument("--repo-root", type=Path, default=_LOELM_ROOT.parent)
    parser.add_argument("--pride-archive", type=Path, required=True)
    parser.add_argument("--huck-archive", type=Path, required=True)
    args = parser.parse_args(argv)
    report = build_analysis(args.repo_root, {
        "pride_and_prejudice": args.pride_archive, "huckleberry_finn": args.huck_archive})
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
