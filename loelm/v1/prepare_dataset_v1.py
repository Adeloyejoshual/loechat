"""Clean English dataset preparation and validation pipeline for LoeLM V1.

Features:
- Reads a rights-reviewed CSV manifest (only approved rows with language=en)
  and requires every accepted document to have an approved entry in the
  human permission register binding its exact document_id + content_sha256.
  A manifest "approved" flag or a licence label alone never suffices.
- Explicitly rejects Taskmaster and other excluded sources.
- Removes corrupted / low-quality documents (replacement chars, non-printable
  ratio, minimum length, excessive repetition).
- Deduplicates documents by normalized SHA-256 hash.
- Performs deterministic document-level train / validation / test splitting.
- Optional, default-off EXPERIMENT (Milestone 55B R3): merge-adjacent
  paragraph grouping within each source file under the unchanged quality
  thresholds, with per-group provenance. Experimental reports use a
  distinct pipeline name and are rejected by the prepared-inputs trust
  boundary; the standard preparation path is unchanged.
- Verifies zero document-hash or normalized-text overlap across splits.
- Tracks per-source document counts, word counts, byte counts, and optional
  tokenizer token counts.
- Never fabricates or silently alters training text.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from data_isolation import reject_evaluation_training_input, reject_experimental_training_input
from v1.permission_register import load_permission_register
from v1.prepared_inputs import POLICY, REPORT_SCHEMA
from v1.config import is_excluded_source

_WHITESPACE_RE = re.compile(r"\s+")
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")

# Preparation variants. The standard variant is the only canonical one;
# merge-adjacent grouping (Milestone 55B R3) is an opt-in experiment whose
# reports carry a distinct pipeline name so the prepared_inputs trust
# boundary (which requires pipeline == "LoeLM-V1-dataset") rejects them.
PREPARATION_VARIANT_STANDARD = "standard_v1"
PREPARATION_VARIANT_MERGE_ADJACENT = "merge_adjacent_v1"
MERGE_ADJACENT_PIPELINE = "LoeLM-V1-dataset-merge-adjacent-experiment"


def normalize_for_hash(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text.strip().lower())


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def document_ids_digest(document_ids) -> str:
    """Canonical digest of a split's sorted source-document ID set."""
    ids = sorted(document_ids)
    return sha256_text("\n".join(ids) + ("\n" if ids else ""))


def is_low_quality_document(
    text: str,
    *,
    min_chars: int = 80,
    min_words: int = 15,
    max_replacement_ratio: float = 0.01,
    max_non_printable_ratio: float = 0.02,
    min_alpha_ratio: float = 0.45,
) -> str | None:
    """Return a rejection reason if a document is corrupted or low-quality, else None."""
    stripped = text.strip()
    if len(stripped) < min_chars:
        return f"too_short_chars({len(stripped)}<{min_chars})"
    words = stripped.split()
    if len(words) < min_words:
        return f"too_short_words({len(words)}<{min_words})"

    total = len(stripped)
    replacement_count = stripped.count("\ufffd")
    if replacement_count / total > max_replacement_ratio:
        return "corrupted_replacement_chars"

    non_printable = sum(1 for ch in stripped if not ch.isprintable() and ch not in "\n\r\t")
    if non_printable / total > max_non_printable_ratio:
        return "high_non_printable_ratio"

    alpha = sum(1 for ch in stripped if ch.isalpha())
    if alpha / total < min_alpha_ratio:
        return "low_alpha_ratio"

    # Reject documents where a single token dominates (degenerate repetition).
    if len(words) >= 40:
        _, top_count = Counter(w.lower() for w in words).most_common(1)[0]
        if top_count / len(words) > 0.35:
            return "excessive_word_repetition"

    return None


def assign_split(doc_key: str, *, val_mod: int = 10, test_mod: int = 20, seed: str = "loelm-v1") -> str:
    """Deterministic document-level split assignment (85% train, 10% val, 5% test)."""
    digest = hashlib.sha256(f"{seed}:{doc_key}".encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) % 20
    if bucket == 0:
        return "test"
    if bucket in (1, 2):
        return "validation"
    return "train"


def _packed_provenance_error(row):
    def field(key):
        return (row.get(key) or "").strip()

    unresolved = {"", "unknown", "missing", "pending", "n/a", "unverified"}
    if field("page_rights_review_status") != "approved" or field("page_rights_evidence").lower() in unresolved:
        return "missing_page_rights_approval"
    if field("dataset_license").lower() in unresolved or not re.fullmatch(r"[0-9a-fA-F]{40}", field("source_revision")):
        return "missing_packed_provenance"
    if not field("document_id"):
        return "missing_document_id"
    # The reviewer supplies a locator in their review register, scoped to this
    # page and version. Never infer permission from the compilation licence.
    try:
        evidence = json.loads(field("page_rights_evidence"))
    except ValueError:
        return "invalid_page_review_reference"
    if not isinstance(evidence, dict):
        return "invalid_page_review_reference"
    ref = evidence.get("review_ref")
    if (not isinstance(ref, str)
            or not re.fullmatch(r"review:[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*", ref)
            or ref.casefold() == field("dataset_license").casefold()
            or evidence.get("document_id") != field("document_id")
            or evidence.get("content_sha256") != field("content_sha256").lower()):
        return "invalid_page_review_reference"
    if not _SHA256_RE.fullmatch(field("remote_archive_sha256").lower()) or not re.fullmatch(r"[0-9]+", field("parquet_row")):
        return "invalid_archive_provenance"
    if field("source_url") == field("archive_url"):
        return "missing_page_url"
    for key in ("source_url", "archive_url"):
        try:
            url = urlsplit(field(key))
            if url.scheme not in ("http", "https") or not url.hostname:
                return "invalid_source_url"
        except ValueError:
            return "invalid_source_url"
    return None


@contextmanager
def _payload_reader():
    """Reuse one packed-file descriptor for consecutive document ranges."""
    with ExitStack() as stack:
        current = stream = None

        def read(path, row):
            nonlocal current, stream
            if path.suffix != ".utf8pack":
                return path.read_bytes()
            if not (row.get("document_id") or "").strip():
                raise ValueError("missing_document_id")
            try:
                start, size = int(row["byte_offset"]), int(row["byte_length"])
            except (KeyError, ValueError, TypeError):
                raise ValueError("invalid_document_range") from None
            if current != path:
                stack.close()
                stream = stack.enter_context(path.open("rb"))
                current = path
            if start < 0 or size <= 0 or start + size > os.fstat(stream.fileno()).st_size:
                raise ValueError("invalid_document_range")
            stream.seek(start)
            return stream.read(size)

        yield read


@contextmanager
def _manifest_snapshot(path: Path, expected_sha256: str | None):
    """Hash the bytes copied, then parse only that private snapshot (including CSV newlines)."""
    digest = hashlib.sha256()
    with tempfile.TemporaryFile() as snapshot:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                snapshot.write(chunk)
        sha = digest.hexdigest()
        if expected_sha256 is not None and sha != expected_sha256.strip().lower():
            raise ValueError("Reviewed manifest SHA-256 mismatch.")
        snapshot.seek(0)
        with io.TextIOWrapper(snapshot, encoding="utf-8", newline="") as text:
            yield text, sha


def build_dataset(
    *,
    manifest_path: Path,
    payload_dir: Path,
    output_dir: Path,
    permission_register_path: Path,
    tokenizer_path: Path | None = None,
    seed: str = "loelm-v1",
    expected_manifest_sha256: str | None = None,
    expected_permission_register_sha256: str | None = None,
    merge_adjacent: bool = False,
) -> dict[str, Any]:
    reject_evaluation_training_input(manifest_path, "LoeLM V1 dataset manifest")
    reject_experimental_training_input(manifest_path, "LoeLM V1 dataset manifest")
    reject_evaluation_training_input(permission_register_path, "LoeLM V1 permission register")
    reject_experimental_training_input(permission_register_path, "LoeLM V1 permission register")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    if not payload_dir.is_dir():
        raise FileNotFoundError(f"Payload directory not found: {payload_dir}")
    # Fail closed before writing anything: the register must parse and, when a
    # pin is supplied, match the independently recorded digest exactly.
    register = load_permission_register(permission_register_path, expected_permission_register_sha256)

    output_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes: set[str] = set()
    seen_document_ids: set[str] = set()
    splits: dict[str, list[str]] = {"train": [], "validation": [], "test": []}
    split_hashes: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}
    split_source_docs: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}

    accepted_by_source: Counter[str] = Counter()
    words_by_source: Counter[str] = Counter()
    bytes_by_source: Counter[str] = Counter()
    rejected_reasons: Counter[str] = Counter()
    excluded_sources_skipped: list[dict[str, str]] = []
    missing_payloads: list[str] = []

    # Milestone 55B R3 experiment state (populated only when merge_adjacent
    # is enabled; the default path below is byte-identical to before).
    grouping_stats: dict[str, int] = {
        "groups_emitted": 0,
        "groups_single_paragraph": 0,
        "groups_multi_paragraph": 0,
        "paragraphs_in_emitted_groups": 0,
        "paragraphs_recovered_below_filter": 0,
        "paragraphs_recovered_starting_with_quote": 0,
        "words_in_recovered_paragraphs": 0,
        "paragraphs_dropped_tail": 0,
        "words_dropped_tail": 0,
        "groups_rejected_duplicate": 0,
        "paragraphs_in_duplicate_rejected_groups": 0,
        "words_in_duplicate_rejected_groups": 0,
    }
    provenance_records: list[dict[str, Any]] = []

    with _manifest_snapshot(manifest_path, expected_manifest_sha256) as (handle, manifest_sha), _payload_reader() as read_payload:
        for row in csv.DictReader(handle):
            dataset_name = (row.get("dataset_name") or "").strip()
            file_name = (row.get("file_name") or "").strip()
            source_url = (row.get("source_url") or "").strip()
            lang = (row.get("language_code") or "").strip().lower()
            rights = (row.get("rights_review_status") or "").strip().lower()
            expected_sha = (row.get("content_sha256") or "").strip().lower()

            if not dataset_name or not file_name:
                rejected_reasons["missing_source_identity"] += 1
                continue

            if not source_url:
                rejected_reasons["missing_source_provenance"] += 1
                continue

            # Hard exclusion: Taskmaster and other explicitly excluded sources.
            match = is_excluded_source(f"{dataset_name} {file_name} {source_url}")
            if match is not None:
                excluded_sources_skipped.append({"dataset_name": dataset_name, "file_name": file_name, "reason": f"excluded_source:{match}"})
                rejected_reasons[f"excluded_source:{match}"] += 1
                continue

            if rights != "approved":
                rejected_reasons[f"rights_not_approved:{rights or 'missing'}"] += 1
                continue

            if lang != "en":
                rejected_reasons[f"non_english:{lang or 'missing'}"] += 1
                continue

            if not expected_sha:
                rejected_reasons["missing_sha256"] += 1
                continue

            if not _SHA256_RE.match(expected_sha):
                rejected_reasons["invalid_sha256_format"] += 1
                continue

            payload_path = payload_dir / file_name
            if not payload_path.resolve().is_relative_to(payload_dir.resolve()):
                rejected_reasons["payload_outside_root"] += 1
                continue
            is_packed = (payload_path.resolve().suffix == ".utf8pack" or payload_path.suffix == ".utf8pack"
                    or row.get("byte_offset") or row.get("byte_length") or row.get("archive_url")
                    or dataset_name == "fineweb-edu-sample-10bt-shard-000")
            if is_packed:
                reason = _packed_provenance_error(row)
                if reason or payload_path.suffix != ".utf8pack":
                    rejected_reasons[reason or "invalid_pack_name"] += 1
                    continue
            if not payload_path.is_file():
                missing_payloads.append(file_name)
                rejected_reasons["missing_payload"] += 1
                continue

            reject_evaluation_training_input(payload_path, "LoeLM V1 dataset payload")
            reject_experimental_training_input(payload_path, "LoeLM V1 dataset payload")
            try:
                raw_bytes = read_payload(payload_path, row)
            except ValueError as exc:
                rejected_reasons[str(exc)] += 1
                continue
            actual_sha = hashlib.sha256(raw_bytes).hexdigest()
            if actual_sha != expected_sha:
                rejected_reasons["sha256_mismatch"] += 1
                continue

            try:
                text = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                rejected_reasons["invalid_utf8"] += 1
                continue

            # Assign one split per original source document so paragraphs from the
            # same source file never cross train / validation / test boundaries.
            source_doc_id = (row.get("document_id") or f"{dataset_name}:{file_name}").strip()

            # One manifest row per exact document version. A reused ID must not
            # silently merge two different source documents into one split unit.
            if source_doc_id in seen_document_ids:
                rejected_reasons["duplicate_document_id"] += 1
                continue
            seen_document_ids.add(source_doc_id)

            # Permission enforcement: the manifest's own "approved" flag and any
            # licence label are never sufficient. The human permission register
            # must contain an approved entry for this exact document version,
            # bound to the same source identity; packed pages must also cite
            # that entry's review_ref. Approval is never derived automatically.
            entry = register.entry_for(source_doc_id, actual_sha)
            if entry is None:
                rejected_reasons["permission_not_in_register"] += 1
                continue
            if not entry.approved:
                rejected_reasons[f"permission_register_not_approved:{entry.human_verification_status}"] += 1
                continue
            row_revision = (row.get("source_revision") or "").strip()
            if (entry.dataset_name != dataset_name or entry.source_url != source_url
                    or (row_revision and entry.source_revision != row_revision)
                    or (not is_packed and entry.file_name != file_name)):
                rejected_reasons["permission_register_source_mismatch"] += 1
                continue
            if is_packed:
                try:
                    evidence = json.loads((row.get("page_rights_evidence") or "").strip())
                except ValueError:
                    evidence = None
                if not isinstance(evidence, dict) or evidence.get("review_ref") != entry.review_ref:
                    rejected_reasons["permission_register_mismatch"] += 1
                    continue

            split_name = assign_split(source_doc_id, seed=seed)

            # Split large source files into paragraph/document blocks for dedup & quality filtering.
            blocks = [b.strip() for b in re.split(r"\n{2,}", text) if b.strip()]
            if merge_adjacent:
                # EXPERIMENT (55B R3, default off): greedy merge-adjacent
                # grouping within this source file only. Paragraphs
                # accumulate in order until the joined group passes the
                # unchanged quality filter; a trailing group that never
                # passes is dropped and counted. Groups never span files,
                # so the document-level split assignment is unaffected.
                # Mirrors the 55A simulation in analyze_data_quality.py.
                buffer: list[tuple[int, str]] = []

                def _emit_group(joined: str) -> None:
                    doc_hash = sha256_text(normalize_for_hash(joined))
                    if doc_hash in seen_hashes:
                        rejected_reasons["duplicate_document"] += 1
                        grouping_stats["groups_rejected_duplicate"] += 1
                        grouping_stats["paragraphs_in_duplicate_rejected_groups"] += len(buffer)
                        grouping_stats["words_in_duplicate_rejected_groups"] += sum(
                            len(b.split()) for _, b in buffer)
                        return
                    seen_hashes.add(doc_hash)
                    splits[split_name].append(joined)
                    split_hashes[split_name].add(doc_hash)
                    split_source_docs[split_name].add(source_doc_id)
                    accepted_by_source[dataset_name] += 1
                    words_by_source[dataset_name] += len(joined.split())
                    bytes_by_source[dataset_name] += len(joined.encode("utf-8"))
                    recovered = [b for _, b in buffer if is_low_quality_document(b) is not None]
                    grouping_stats["groups_emitted"] += 1
                    grouping_stats["groups_single_paragraph" if len(buffer) == 1
                                   else "groups_multi_paragraph"] += 1
                    grouping_stats["paragraphs_in_emitted_groups"] += len(buffer)
                    grouping_stats["paragraphs_recovered_below_filter"] += len(recovered)
                    grouping_stats["paragraphs_recovered_starting_with_quote"] += sum(
                        1 for b in recovered if b.lstrip().startswith(("\u201c", '"')))
                    grouping_stats["words_in_recovered_paragraphs"] += sum(
                        len(b.split()) for b in recovered)
                    provenance_records.append({
                        "source_doc_id": source_doc_id,
                        "file_name": file_name,
                        "dataset_name": dataset_name,
                        "split": split_name,
                        "paragraph_start": buffer[0][0],
                        "paragraph_end": buffer[-1][0],
                        "paragraph_count": len(buffer),
                        "recovered_paragraphs": len(recovered),
                        "words": len(joined.split()),
                        "group_normalized_sha256": doc_hash,
                    })

                for index, block in enumerate(blocks):
                    buffer.append((index, block))
                    joined = "\n\n".join(b for _, b in buffer)
                    if is_low_quality_document(joined) is None:
                        _emit_group(joined)
                        buffer = []
                if buffer:
                    grouping_stats["paragraphs_dropped_tail"] += len(buffer)
                    grouping_stats["words_dropped_tail"] += sum(
                        len(b.split()) for _, b in buffer)
                continue
            for block in blocks:
                reason = is_low_quality_document(block)
                if reason is not None:
                    rejected_reasons[reason] += 1
                    continue

                doc_hash = sha256_text(normalize_for_hash(block))
                if doc_hash in seen_hashes:
                    rejected_reasons["duplicate_document"] += 1
                    continue
                seen_hashes.add(doc_hash)

                splits[split_name].append(block)
                split_hashes[split_name].add(doc_hash)
                split_source_docs[split_name].add(source_doc_id)
                accepted_by_source[dataset_name] += 1
                words_by_source[dataset_name] += len(block.split())
                bytes_by_source[dataset_name] += len(block.encode("utf-8"))

    # Verify zero cross-split leakage (both source-document IDs and text hashes).
    train_val = split_hashes["train"] & split_hashes["validation"]
    train_test = split_hashes["train"] & split_hashes["test"]
    val_test = split_hashes["validation"] & split_hashes["test"]
    if train_val or train_test or val_test:
        raise RuntimeError(
            f"Text-hash leakage detected across splits: train/val={len(train_val)}, "
            f"train/test={len(train_test)}, val/test={len(val_test)}"
        )

    src_train_val = split_source_docs["train"] & split_source_docs["validation"]
    src_train_test = split_source_docs["train"] & split_source_docs["test"]
    src_val_test = split_source_docs["validation"] & split_source_docs["test"]
    if src_train_val or src_train_test or src_val_test:
        raise RuntimeError(
            f"Source-document leakage detected across splits: train/val={len(src_train_val)}, "
            f"train/test={len(src_train_test)}, val/test={len(src_val_test)}"
        )

    tokenizer = None
    if tokenizer_path is not None:
        from bpe_tokenizer import LoeLMBPETokenizer
        tokenizer = LoeLMBPETokenizer.from_file(tokenizer_path)

    split_stats: dict[str, Any] = {}
    for split_name, docs in splits.items():
        joined = "\n\n".join(docs) + ("\n" if docs else "")
        out_file = output_dir / f"{split_name}.txt"
        out_file.write_bytes(joined.encode("utf-8"))
        stat: dict[str, Any] = {
            "path": str(out_file),
            "source_documents": len(split_source_docs[split_name]),
            "document_ids": sorted(split_source_docs[split_name]),
            "document_ids_sha256": document_ids_digest(split_source_docs[split_name]),
            "documents": len(docs),
            "words": len(joined.split()),
            "bytes": len(joined.encode("utf-8")),
            "sha256": hashlib.sha256(joined.encode("utf-8")).hexdigest(),
        }
        if tokenizer is not None and docs:
            stat["tokens"] = len(tokenizer.encode(joined))
        split_stats[split_name] = stat

    report: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA,
        "manifest_sha256": manifest_sha,
        "permission_register_sha256": register.sha256,
        "rights_policy": POLICY,
        "pipeline": "LoeLM-V1-dataset",
        "manifest": str(manifest_path),
        "payload_dir": str(payload_dir),
        "seed": seed,
        "leakage_check": "passed",
        "splits": split_stats,
        "accepted_documents_by_source": dict(accepted_by_source),
        "accepted_words_by_source": dict(words_by_source),
        "accepted_bytes_by_source": dict(bytes_by_source),
        "rejected_reasons": dict(rejected_reasons),
        "excluded_sources_skipped": excluded_sources_skipped,
        "missing_payloads": missing_payloads,
    }
    if merge_adjacent:
        # Experiment reports are deliberately NOT canonical preparation
        # reports: the distinct pipeline name makes prepared_inputs.
        # verified_splits reject them, so experimental output can never be
        # consumed as training input by accident.
        report["pipeline"] = MERGE_ADJACENT_PIPELINE
        report["preparation_variant"] = PREPARATION_VARIANT_MERGE_ADJACENT
        report["merge_adjacent_experiment"] = dict(grouping_stats)
        (output_dir / "merge_adjacent_provenance.json").write_bytes(
            (json.dumps({"preparation_variant": PREPARATION_VARIANT_MERGE_ADJACENT,
                         "records": provenance_records}, indent=2) + "\n").encode("utf-8"))
    report_path = output_dir / "dataset_report.json"
    report_path.write_bytes(_report_bytes(report))
    return report


def _report_bytes(report):
    return (json.dumps(report, indent=2) + "\n").encode("utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--permission-register", type=Path, required=True,
                        help="Human permission register CSV binding each exact document version to its review record.")
    parser.add_argument("--expected-permission-register-sha256", help="Verify an independently recorded register digest.")
    parser.add_argument("--expected-manifest-sha256", help="Verify an independently recorded reviewed-manifest digest.")
    parser.add_argument("--payload-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/artifacts/v1/dataset"))
    parser.add_argument("--tokenizer", type=Path, default=None,
                        help="Optional trained BPE tokenizer JSON to count tokens per split.")
    parser.add_argument("--seed", type=str, default="loelm-v1")
    parser.add_argument("--merge-adjacent", action="store_true",
                        help="EXPERIMENT (Milestone 55B R3, default off): merge-adjacent paragraph "
                             "grouping within source files on top of the unchanged quality filter. "
                             "Output is an experiment artifact, not canonical preparation; its report "
                             "is rejected by v1.prepared_inputs.verified_splits.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = build_dataset(
        manifest_path=args.manifest,
        permission_register_path=args.permission_register,
        expected_permission_register_sha256=args.expected_permission_register_sha256,
        expected_manifest_sha256=args.expected_manifest_sha256,
        payload_dir=args.payload_dir,
        output_dir=args.output_dir,
        tokenizer_path=args.tokenizer,
        seed=args.seed,
        merge_adjacent=args.merge_adjacent,
    )
    print(json.dumps(report, indent=2))
    print("Preparation report SHA-256:", hashlib.sha256(_report_bytes(report)).hexdigest())


if __name__ == "__main__":
    main()
