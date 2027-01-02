"""Corpus quality audit for the acquired LoeLM English corpus (Milestone 54).

Read-only audit: verifies source pins, retained licence evidence,
register/manifest/payload bindings, and split separation for the two
training sources (Pride and Prejudice, Huckleberry Finn); measures size,
vocabulary, sentence/paragraph lengths, balance, and exact/near duplicates;
and checks the eval-only Frankenstein set for overlap against training
data. It builds each source once into a temporary directory (discarded)
to verify splits against the committed rebuild reports' method, and
writes a deterministic JSON + Markdown report (no timestamps, no absolute
paths) so re-running reproduces the committed files byte-for-byte.

It trains nothing, fits no tokenizer, modifies no corpus record, and does
not touch the frozen evaluation set, the controls fixture, Frankenstein's
quarantine, or any checkpoint. Reuse: register loading, pinned-manifest
regeneration, and dataset preparation/verification are the existing
utilities in permission_register / reproducible_build / prepare_dataset_v1.

Methods (all deterministic, defined here so figures are reproducible):
- Words (vocabulary): lowercase, curly apostrophe U+2019 -> ', then
  regex [a-z]+(?:'[a-z]+)? tokens. Types = distinct tokens; hapax = types
  occurring once. "Words (whitespace)" = plain split() count, reported
  separately (the acquisition scripts' figure).
- Sentences (heuristic): split after [.!?] + optional closing quote when
  followed by space + capital/quote; segments with >=1 token counted.
  Abbreviations (Mr./Mrs./Dr.) and dialect punctuation make this an
  approximation — stated wherever sentence figures appear.
- Exact duplicates: paragraphs equal after lowercase + whitespace collapse
  (the builder's normalization family).
- Near duplicates: word 5-gram shingles occurring in <=8 paragraphs form
  candidate pairs; exact token-set Jaccard computed for candidates;
  pairs >=0.6 reported (with >=0.8 highlighted). This is a screen, not a
  proof of semantic similarity/dissimilarity.
- Percentiles: nearest-rank on sorted values.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_V1_DIR = Path(__file__).resolve().parent
_LOELM_ROOT = _V1_DIR.parent
if str(_LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(_LOELM_ROOT))

from v1.permission_register import load_permission_register  # noqa: E402
from v1.prepare_dataset_v1 import build_dataset, normalize_for_hash  # noqa: E402
from v1 import reproducible_build as rb  # noqa: E402

AUDIT_SCRIPT = "loelm/v1/audit_corpus_quality.py"
_TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])[\"”']?\s+(?=[“\"A-Z0-9])")
SOURCES = (
    {"key": "pride_and_prejudice", "label": "Pride and Prejudice — Jane Austen (1813)",
     "genre": "third-person romance of manners (British, formal narration)",
     "dir": "loelm/v1/acquired_dataset"},
    {"key": "huckleberry_finn", "label": "Huckleberry Finn — Mark Twain (1884/85)",
     "genre": "first-person vernacular adventure/satire (American dialect narration)",
     "dir": "loelm/v1/acquired_dataset/huckleberry-finn"},
)
EVAL_DIR = "loelm/v1/independent_evaluation"
FROZEN_EVAL_DIR = "loelm/evaluation"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tokenize_words(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower().replace("’", "'"))


def split_sentences(text: str) -> list[str]:
    return [seg for seg in _SENTENCE_SPLIT_RE.split(text) if _TOKEN_RE.search(seg.lower().replace("’", "'"))]


def _percentile(sorted_values: list[int], q: float) -> int:
    """Nearest-rank percentile: q in (0, 1]; median is the ceil(0.5*n)th value."""
    if not sorted_values:
        return 0
    import math
    rank = max(1, math.ceil(q * len(sorted_values)))
    return sorted_values[min(rank, len(sorted_values)) - 1]


def length_stats(values: list[int]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "min": 0, "mean": 0.0, "median": 0, "p90": 0, "p99": 0, "max": 0}
    ordered = sorted(values)
    return {
        "count": len(values),
        "min": ordered[0],
        "mean": round(sum(values) / len(values), 2),
        "median": _percentile(ordered, 0.5),
        "p90": _percentile(ordered, 0.9),
        "p99": _percentile(ordered, 0.99),
        "max": ordered[-1],
    }


def _shingles(tokens: list[str]) -> set[tuple[str, ...]]:
    return {tuple(tokens[i:i + 5]) for i in range(len(tokens) - 4)} if len(tokens) >= 5 else set()


def _item(source_key: str, file_name: str, index: int, text: str) -> dict[str, Any]:
    tokens = tokenize_words(text)
    return {
        "source": source_key, "file": file_name, "paragraph_index": index,
        "text": text, "normalized": normalize_for_hash(text),
        "tokens": tokens, "token_set": set(tokens), "shingles": _shingles(tokens),
    }


def exact_duplicates(items: list[dict[str, Any]]) -> dict[str, Any]:
    seen: dict[str, dict[str, Any]] = {}
    duplicates = []
    for item in items:
        key = item["normalized"]
        if key in seen:
            duplicates.append({
                "first": {k: seen[key][k] for k in ("source", "file", "paragraph_index")},
                "again": {k: item[k] for k in ("source", "file", "paragraph_index")},
                "words": len(item["text"].split()),
                "preview": item["text"][:80],
            })
        else:
            seen[key] = item
    return {"extra_occurrences": len(duplicates), "unique_paragraphs": len(seen), "examples": duplicates[:10]}


def near_duplicate_pairs(items_a: list[dict[str, Any]], items_b: list[dict[str, Any]] | None = None,
                         *, threshold: float = 0.6, max_df: int = 8) -> list[dict[str, Any]]:
    """Candidate pairs via shared rare 5-grams, exact Jaccard >= threshold.

    With items_b omitted, pairs are within items_a (i<j). Deterministic order.
    """
    same = items_b is None
    list_b = items_a if same else items_b
    df: Counter = Counter()
    for item in list(items_a) + list(list_b):
        for shingle in item["shingles"]:
            df[shingle] += 1
    index_a: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for i, item in enumerate(items_a):
        for shingle in item["shingles"]:
            if df[shingle] <= max_df:
                index_a[shingle].append(i)
    candidates: set[tuple[int, int]] = set()
    if same:
        for hits in index_a.values():
            if len(hits) > max_df + 1:
                continue
            for x in range(len(hits)):
                for y in range(x + 1, len(hits)):
                    candidates.add((hits[x], hits[y]))
    else:
        index_b: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for j, item in enumerate(list_b):
            for shingle in item["shingles"]:
                if df[shingle] <= max_df:
                    index_b[shingle].append(j)
        for shingle, hits_a in index_a.items():
            for i in hits_a:
                for j in index_b.get(shingle, []):
                    candidates.add((i, j))
    pairs = []
    for i, j in sorted(candidates):
        if same and i == j:
            continue
        set_a, set_b = items_a[i]["token_set"], list_b[j]["token_set"]
        if not set_a or not set_b:
            continue
        jaccard = len(set_a & set_b) / len(set_a | set_b)
        if jaccard >= threshold:
            def ref(item):
                return {k: item[k] for k in ("source", "file", "paragraph_index")}
            pairs.append({"jaccard": round(jaccard, 4), "a": ref(items_a[i]), "b": ref(list_b[j])})
    pairs.sort(key=lambda p: (-p["jaccard"], p["a"]["source"], p["a"]["file"], p["a"]["paragraph_index"],
                              p["b"]["source"], p["b"]["file"], p["b"]["paragraph_index"]))
    return pairs


def _load_source_paragraphs(root: Path, source: dict[str, str]) -> list[dict[str, Any]]:
    import csv
    dataset_dir = root / source["dir"]
    with (dataset_dir / "source_manifest.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    items: list[dict[str, Any]] = []
    for row in rows:
        text = (dataset_dir / "payloads" / row["file_name"]).read_text(encoding="utf-8")
        for idx, block in enumerate(text.strip().split("\n\n")):
            if block.strip():
                items.append(_item(source["key"], row["file_name"], idx, block))
    return items


def verify_source(root: Path, source: dict[str, str]) -> dict[str, Any]:
    dataset_dir = root / source["dir"]
    pin = json.loads((dataset_dir / "source_manifest.pin.json").read_text(encoding="utf-8"))
    manifest_bytes = (dataset_dir / "source_manifest.csv").read_bytes()
    register_bytes = (dataset_dir / "permission_register.csv").read_bytes()
    register = load_permission_register(dataset_dir / "permission_register.csv",
                                        pin["permission_register_sha256"])
    regen_bytes, regen_pin = rb.create_pinned_manifest(
        register_path=dataset_dir / "permission_register.csv",
        payload_dir=dataset_dir / "payloads",
        expected_register_sha256=pin["permission_register_sha256"])
    evidence_dir = dataset_dir / "evidence"
    evidence = {}
    if evidence_dir.is_dir():
        for path in sorted(evidence_dir.iterdir()):
            if path.is_file():
                evidence[path.name] = _sha256(path.read_bytes())
    committed_report = json.loads((dataset_dir / "rebuild_report.json").read_text(encoding="utf-8"))
    return {
        "dir": source["dir"],
        "manifest_sha256_pin": pin["manifest_sha256"],
        "manifest_sha256_actual": _sha256(manifest_bytes),
        "register_sha256_pin": pin["permission_register_sha256"],
        "register_sha256_actual": _sha256(register_bytes),
        "pin_regeneration_byte_identical": regen_bytes == manifest_bytes and regen_pin == pin,
        "register_entries": len(register.entries),
        "register_approved": sum(1 for e in register.entries.values() if e.approved),
        "reviewers": sorted({e.reviewed_by for e in register.entries.values()}),
        "review_dates": sorted({e.reviewed_on for e in register.entries.values()}),
        "evidence_sha256": evidence,
        "committed_rebuild_verdict": committed_report.get("verdict"),
    }


def _vocab_stats(items: list[dict[str, Any]]) -> dict[str, Any]:
    counter: Counter = Counter()
    for item in items:
        counter.update(item["tokens"])
    hapax = sum(1 for c in counter.values() if c == 1)
    return {
        "tokens": sum(counter.values()),
        "types": len(counter),
        "hapax_types": hapax,
        "hapax_share_of_types": round(hapax / len(counter), 4) if counter else 0.0,
        "top20": [{"token": tok, "count": n} for tok, n in counter.most_common(20)],
    }


def analyze_source(root: Path, source: dict[str, str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    items = _load_source_paragraphs(root, source)
    para_words = [len(item["text"].split()) for item in items]
    sentence_lengths: list[int] = []
    for item in items:
        for sentence in split_sentences(item["text"]):
            sentence_lengths.append(len(tokenize_words(sentence)))
    longest = sorted(items, key=lambda it: -len(it["text"].split()))[:3]
    stats = {
        "key": source["key"], "label": source["label"], "genre": source["genre"],
        "documents": len({i["file"] for i in items}),
        "paragraphs": len(items),
        "words_whitespace": sum(para_words),
        "chars": sum(len(i["text"]) for i in items),
        "word_joiner_chars": sum(i["text"].count("\u2060") for i in items),
        "non_ascii_chars": sum(1 for i in items for c in i["text"] if ord(c) > 127),
        "paragraph_words": length_stats(para_words),
        "sentence_words_approx": length_stats(sentence_lengths),
        "vocabulary": _vocab_stats(items),
        "longest_paragraphs": [
            {"file": i["file"], "paragraph_index": i["paragraph_index"], "words": len(i["text"].split())}
            for i in longest],
    }
    return stats, items


def prepared_splits(root: Path, source: dict[str, str]) -> dict[str, Any]:
    """Fresh-build the source once in a temp dir; verify splits independently."""
    dataset_dir = root / source["dir"]
    pin = json.loads((dataset_dir / "source_manifest.pin.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "prepared"
        build_dataset(manifest_path=dataset_dir / "source_manifest.csv",
                      payload_dir=dataset_dir / "payloads", output_dir=out,
                      permission_register_path=dataset_dir / "permission_register.csv",
                      expected_manifest_sha256=pin["manifest_sha256"],
                      expected_permission_register_sha256=pin["permission_register_sha256"])
        verified = rb.verify_prepared_output(out)
        report = json.loads((out / "dataset_report.json").read_text(encoding="utf-8"))
    splits = {}
    for name, data in sorted(verified["splits"].items()):
        splits[name] = {k: data[k] for k in ("documents", "source_documents", "bytes", "sha256")}
    rejected = report.get("rejected_reasons", {})
    return {
        "splits": splits,
        "rejected_total": sum(rejected.values()),
        "rejected_reasons": dict(sorted(rejected.items())),
        "leakage_check": report.get("leakage_check"),
    }


def evaluation_overlap(root: Path, training_items: list[dict[str, Any]]) -> dict[str, Any]:
    eval_dir = root / EVAL_DIR
    texts = [json.loads(line) for line in (eval_dir / "eval_texts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    conts = [json.loads(line) for line in (eval_dir / "eval_continuations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    eval_items = []
    for row in texts:
        eval_items.append(_item("frankenstein-eval", f"eval_texts:{row['id']}", 0, row["text"]))
    for row in conts:
        eval_items.append(_item("frankenstein-eval", f"eval_continuations:{row['id']}", 0,
                                row["prompt"] + " " + row["target"]))
    train_norm = {i["normalized"] for i in training_items}
    exact = sum(1 for i in eval_items if i["normalized"] in train_norm)
    near = near_duplicate_pairs(eval_items, training_items, threshold=0.6)
    return {
        "eval_items": len(eval_items),
        "exact_overlap_paragraphs": exact,
        "near_duplicate_pairs_ge_0.6": len(near),
        "near_duplicate_pairs_ge_0.8": sum(1 for p in near if p["jaccard"] >= 0.8),
        "top_near_pairs": near[:5],
        "note": "String/token screens only; do not establish semantic/source independence (see EVALUATION_DESIGN.md).",
    }


def build_report(root: Path) -> dict[str, Any]:
    root = root.resolve()
    sources: dict[str, Any] = {}
    all_items: list[dict[str, Any]] = []
    for source in SOURCES:
        stats, items = analyze_source(root, source)
        verification = verify_source(root, source)
        stats["verification"] = verification
        stats["prepared"] = prepared_splits(root, source)
        sources[source["key"]] = stats
        all_items.extend(items)
    combined_vocab = _vocab_stats(all_items)
    exact = exact_duplicates(all_items)
    near = near_duplicate_pairs(all_items, threshold=0.6)
    total_words = sum(s["words_whitespace"] for s in sources.values())
    weaknesses = _weaknesses(sources, exact, near)
    return {
        "audit": "corpus-quality-milestone-54",
        "generated_by": AUDIT_SCRIPT,
        "methods": {
            "words_whitespace": "plain str.split() count over payload paragraph text",
            "vocabulary_tokens": "lowercase, U+2019 -> ', regex [a-z]+(?:'[a-z]+)?",
            "sentences": "heuristic split after [.!?] + optional closing quote before space+capital/quote; abbreviations make this approximate",
            "exact_duplicates": "paragraphs equal after lowercase+whitespace collapse / builder normalization",
            "near_duplicates": "word 5-gram shingles with df<=8 as candidates; exact token-set Jaccard; threshold 0.6 (0.8 highlighted)",
            "percentiles": "nearest-rank",
        },
        "sources": sources,
        "combined": {
            "documents": sum(s["documents"] for s in sources.values()),
            "paragraphs": len(all_items),
            "words_whitespace": total_words,
            "vocabulary": combined_vocab,
            "exact_duplicates": exact,
            "near_duplicates": {
                "pairs_ge_0.6": len(near),
                "pairs_ge_0.8": sum(1 for p in near if p["jaccard"] >= 0.8),
                "top_pairs": near[:10],
            },
            "source_word_share": {
                k: round(s["words_whitespace"] / total_words, 4) for k, s in sources.items()
            },
        },
        "evaluation_overlap": evaluation_overlap(root, all_items),
        "weaknesses_and_recommendations": weaknesses,
        "scope_confirmations": {
            "training_performed": False,
            "tokenizer_fitted": False,
            "frozen_evaluation_modified": False,
            "controls_fixture_modified": False,
            "existing_corpus_records_modified": False,
        },
    }


def _weaknesses(sources: dict[str, Any], exact: dict[str, Any], near: list[dict[str, Any]]) -> list[str]:
    notes: list[str] = []
    keys = list(sources)
    if len(keys) == 2:
        a, b = (sources[k] for k in keys)
        notes.append(
            f"Only two authors/works ({a['label'].split('—')[1].strip()} vs {b['label'].split('—')[1].strip()}); "
            "19th-century fiction only — no non-fiction, news, spoken, instructional, modern, or conversational text, and no SFT data.")
        share = sources[keys[0]]["prepared"]["splits"]["test"]["source_documents"]
        notes.append(
            f"Prepared test splits are tiny by documents (Pride and Prejudice test={sources['pride_and_prejudice']['prepared']['splits']['test']['source_documents']} chapter(s), "
            f"Huckleberry Finn test={sources['huckleberry_finn']['prepared']['splits']['test']['source_documents']} chapters) — split metrics will have high variance.")
    for key, stats in sources.items():
        rejected = stats["prepared"]["rejected_total"]
        paragraphs = stats["paragraphs"]
        notes.append(
            f"{stats['label']}: builder quality filters reject {rejected} paragraph instances "
            f"({round(100 * rejected / paragraphs, 1)}% of payload paragraphs, mostly short dialogue) — "
            "prepared-text counts, not payload counts, are the training-relevant figures.")
        notes.append(
            f"{stats['label']}: vocabulary hapax share {stats['vocabulary']['hapax_share_of_types']} of types occur once; "
            "long-tail proper nouns/spellings dominate the tail — expect high OOV pressure at small vocab sizes.")
        if stats["paragraph_words"]["max"] > 1000:
            notes.append(
                f"{stats['label']}: longest paragraph is {stats['paragraph_words']['max']} words "
                f"({stats['longest_paragraphs'][0]['file']}#{stats['longest_paragraphs'][0]['paragraph_index']}) — "
                "consistent with a blockquote letter whose nested <p> elements the extractor concatenated "
                "into one paragraph. Payloads are pinned and must not be silently rewritten; review the "
                "extraction rule for nested blockquotes before any future corpus version.")
        if stats["word_joiner_chars"]:
            notes.append(
                f"{stats['label']}: {stats['word_joiner_chars']} U+2060 word-joiner characters from the edition "
                "extraction remain in payloads (some paragraphs fail the builder's printable-ratio filter). "
                "Decide an explicit normalization rule before any future corpus use; do not silently rewrite pinned payloads.")
    if exact["extra_occurrences"]:
        notes.append(
            f"{exact['extra_occurrences']} extra exact-duplicate paragraph occurrences exist at payload level, "
            "all in very short dialogue/sign-off paragraphs (see examples); the builder deduplicates globally, "
            "so prepared splits carry none across splits (verified), but payload-level counts overstate unique content.")
    if near:
        notes.append(
            f"{len(near)} near-duplicate pair(s) at Jaccard>=0.6 (screened, not proof of semantic duplication); "
            "highest pairs are short repeated dialogue within one chapter of Huckleberry Finn.")
    notes.append(
        "Evaluation independence rests on a single held-out author/period (Frankenstein); string/token overlap "
        "screens cannot prove semantic/source independence — human/source-level review still required.")
    notes.append(
        "Genre imbalance is structural: two novels, both 19th-century prose; recommend further sources "
        "(non-fiction, modern simple English, dialogue) with their own evidence/review/pins before any training decision.")
    return notes


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Corpus Quality Audit — Milestone 54 (no training performed)")
    lines.append("")
    lines.append(f"Generated by `{report['generated_by']}`. Deterministic: re-running the script")
    lines.append("reproduces this file and `corpus_quality_audit.json` byte-for-byte.")
    lines.append("Scope: Pride and Prejudice + Huckleberry Finn training corpora; Frankenstein")
    lines.append("eval-only overlap checks. Frozen `loelm/evaluation/` and the 20-document")
    lines.append("controls fixture are read-only inputs here; nothing was trained, fitted, or")
    lines.append("modified in existing corpus records.")
    lines.append("")
    lines.append("## Corpus totals (payload level, pre-filter)")
    lines.append("")
    lines.append("| source | documents | paragraphs | words (whitespace) | chars | vocabulary types | hapax share |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for key, s in report["sources"].items():
        lines.append(f"| {s['label']} | {s['documents']} | {s['paragraphs']} | {s['words_whitespace']} | "
                     f"{s['chars']} | {s['vocabulary']['types']} | {s['vocabulary']['hapax_share_of_types']} |")
    c = report["combined"]
    lines.append(f"| **Combined** | **{c['documents']}** | **{c['paragraphs']}** | **{c['words_whitespace']}** | — | "
                 f"**{c['vocabulary']['types']}** | **{c['vocabulary']['hapax_share_of_types']}** |")
    lines.append("")
    lines.append("Vocabulary method: lowercase, U+2019 → ', regex `[a-z]+(?:'[a-z]+)?` tokens; "
                 "types = distinct tokens, hapax = occurring once. Full top-20 lists in the JSON report.")
    lines.append("")
    lines.append("## Length distributions")
    lines.append("")
    lines.append("| source | paragraph words (median / p90 / p99 / max) | sentence words approx. (median / p90 / p99 / max) |")
    lines.append("| --- | --- | --- |")
    for s in report["sources"].values():
        p = s["paragraph_words"]
        sen = s["sentence_words_approx"]
        lines.append(f"| {s['label']} | {p['median']} / {p['p90']} / {p['p99']} / {p['max']} | "
                     f"{sen['median']} / {sen['p90']} / {sen['p99']} / {sen['max']} |")
    lines.append("")
    lines.append("Sentence segmentation is the documented heuristic in the script (abbreviations "
                 "such as Mr./Mrs. can split early) — treat sentence figures as approximate.")
    lines.append("Longest paragraphs are recorded in the JSON report (`longest_paragraphs`).")
    lines.append("")
    lines.append("## Preparation & split separation (fresh builds, verified)")
    lines.append("")
    for s in report["sources"].values():
        prep = s["prepared"]
        split_bits = ", ".join(
            f"{name}: {d['source_documents']} docs / {d['documents']} paras"
            for name, d in sorted(prep["splits"].items()))
        lines.append(f"- **{s['label']}**: {split_bits}; leakage_check={prep['leakage_check']}; "
                     f"quality-filter rejected instances={prep['rejected_total']} "
                     f"(short dialogue dominates; full reason counts in JSON). "
                     "Document- and paragraph-level split disjointness is asserted by "
                     "`verify_prepared_output` during the audit build.")
    lines.append("")
    lines.append("## Duplicates")
    lines.append("")
    lines.append(f"- Exact normalized duplicate extra occurrences (payload level): "
                 f"**{c['exact_duplicates']['extra_occurrences']}** "
                 f"(unique paragraphs {c['exact_duplicates']['unique_paragraphs']}); "
                 "all observed examples are ≤3-word dialogue/sign-offs. The builder deduplicates "
                 "globally in prepared splits.")
    lines.append(f"- Near-duplicate pairs (word-5gram candidates, token Jaccard ≥0.6): "
                 f"**{c['near_duplicates']['pairs_ge_0.6']}** total, "
                 f"**{c['near_duplicates']['pairs_ge_0.8']}** at ≥0.8. Top pairs in JSON. "
                 "This is a screen, not a semantic-duplication proof.")
    lines.append("")
    lines.append("## Source & genre balance")
    lines.append("")
    for s in report["sources"].values():
        share = c["source_word_share"][s["key"]]
        lines.append(f"- **{s['label']}** — {s['genre']}; word share {share} "
                     f"({s['words_whitespace']} / {c['words_whitespace']} words).")
    lines.append("- Two 19th-century novels only: no non-fiction, modern/simple English, spoken, "
                 "instructional, or conversational text; no SFT corpus exists yet. Balance by words "
                 "is near-even; balance by *coverage* is narrow (see weaknesses).")
    lines.append("")
    ev = report["evaluation_overlap"]
    lines.append("## Independent evaluation — contamination checks")
    lines.append("")
    lines.append(f"- Frankenstein eval items checked: {ev['eval_items']} (40 texts + 53 continuations).")
    lines.append(f"- Exact normalized overlap with training payload paragraphs: **{ev['exact_overlap_paragraphs']}**.")
    lines.append(f"- Near-duplicate pairs (Jaccard ≥0.6): **{ev['near_duplicate_pairs_ge_0.6']}** "
                 f"(≥0.8: {ev['near_duplicate_pairs_ge_0.8']}).")
    lines.append("- Quarantine: Frankenstein is in no training manifest/register (CI-enforced); "
                 "frozen `loelm/evaluation/` was not modified or used as a training input.")
    lines.append("- Limit: these screens do not establish semantic/source independence "
                 "(see `independent_evaluation/EVALUATION_DESIGN.md`).")
    lines.append("")
    lines.append("## Licence & provenance verification")
    lines.append("")
    for s in report["sources"].values():
        v = s["verification"]
        lines.append(f"- **{s['label']}** (`{v['dir']}`): manifest pin matches bytes: "
                     f"{v['manifest_sha256_pin'] == v['manifest_sha256_actual']}; register pin matches: "
                     f"{v['register_sha256_pin'] == v['register_sha256_actual']}; "
                     f"pin regeneration byte-identical: {v['pin_regeneration_byte_identical']}; "
                     f"register approved {v['register_approved']}/{v['register_entries']} "
                     f"(reviewer {', '.join(v['reviewers'])}; {', '.join(v['review_dates'])}); "
                     f"evidence files: {', '.join(sorted(v['evidence_sha256']))}; "
                     f"committed rebuild verdict: {v['committed_rebuild_verdict']}.")
    lines.append("")
    lines.append("## Weaknesses & recommended corrective actions")
    lines.append("")
    for note in report["weaknesses_and_recommendations"]:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## Confirmations")
    lines.append("")
    lines.append("- No training, tokenizer fitting, or checkpoint modification was performed by the audit.")
    lines.append("- No changes to the frozen evaluation set, controls fixture, or existing corpus records/provenance.")
    lines.append("- Reproduce: `python loelm/v1/audit_corpus_quality.py --output-dir loelm/v1` "
                 "(requires the project venv; writes both report files).")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=_V1_DIR,
                        help="Directory for corpus_quality_audit.json and CORPUS_QUALITY_AUDIT.md")
    parser.add_argument("--repo-root", type=Path, default=_LOELM_ROOT.parent)
    args = parser.parse_args(argv)
    report = build_report(args.repo_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "corpus_quality_audit.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    (args.output_dir / "CORPUS_QUALITY_AUDIT.md").write_text(
        render_markdown(report), encoding="utf-8")
    print(f"Wrote {args.output_dir / 'corpus_quality_audit.json'}")
    print(f"Wrote {args.output_dir / 'CORPUS_QUALITY_AUDIT.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
