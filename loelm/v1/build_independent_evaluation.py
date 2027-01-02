"""Build the independent evaluation set from Frankenstein (eval-only source).

Source: Standard Ebooks *Frankenstein* (Mary Shelley; SE base text is the
1831 edition) at a pinned commit, retained in
`loelm/v1/independent_evaluation/evidence/`. This source is **reserved for
evaluation**: it is deliberately not part of either training corpus
(Pride and Prejudice, Huckleberry Finn) or the 20-document controls
fixture, and must not be added to a training manifest/register. Tests
assert no training artifact references it.

Items are selected mechanically (no hand-picked content), from numbered
chapter paragraphs only (the prefatory letters are excluded by the
selection rule and recorded in provenance):

- Held-out texts (`eval_texts.jsonl`): every 17th paragraph in flattened
  chapter order (global index % 17 == 16), for perplexity-style scoring.
- Continuations (`eval_continuations.jsonl`): from the remaining
  paragraphs of at least 40 words containing a sentence boundary (first
  sentence = prompt, remainder = target), every 9th eligible paragraph.
  The two item sets are disjoint by construction.

The archive and licence hashes are verified fail-closed exactly as in
acquisition. Writes evidence files, the two JSONL item files, and
`provenance.json` (pin, hashes, selection rules, per-chapter counts) so
anyone with the pinned archive can reproduce the items byte-for-byte.
No training, tokenizer fitting, or checkpoint work is performed.
Design rationale and limits: see `independent_evaluation/EVALUATION_DESIGN.md`.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

_V1_DIR = Path(__file__).resolve().parent


def _load_sibling(module_name: str):
    path = _V1_DIR / f"{module_name}.py"
    spec = importlib.util.spec_from_file_location(module_name + "_sibling", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load sibling module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve via sys.modules[cls.__module__]
    spec.loader.exec_module(module)
    return module


_gacq = _load_sibling("acquire_standard_ebooks")

SPEC = _gacq.WorkSpec(
    repo="standardebooks/mary-shelley_frankenstein",
    commit="ada1de28360d7392f761c68af9fea2bc9bb4f3a5",
    archive_sha256="b01d2ac69a3ec31ca541fbe368b353e9ef25e7924beccb07e90d3f7856fa8beb",
    license_sha256="d43a48ec63e94be9703699b5725bf301d8890c72f3b2038142a55b834837fb19",
    dataset_name="standardebooks-frankenstein-eval-only",
    document_prefix="standardebooks:frankenstein-eval",
    evidence_location="loelm/v1/independent_evaluation/evidence/LICENSE.md",
    licence_basis="Mary Shelley (d. 1851); 1831 edition text - public domain; "
                  "Standard Ebooks edition contributions under CC0 1.0. EVAL ONLY - see EVALUATION_DESIGN.md.",
)

TEXT_STRIDE = 17
CONTINUATION_STRIDE = 9
_SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def _first_sentence_split(text: str) -> tuple[str, str] | None:
    match = _SENTENCE_END.search(text)
    if match is None:
        return None
    prompt = text[: match.end()].strip()
    target = text[match.end():].strip()
    if len(prompt.split()) < 5 or len(target.split()) < 10:
        return None
    return prompt, target


def select_items(chapters: dict[int, list[str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic disjoint selection. Pure function of the paragraphs."""
    flat: list[tuple[int, int, str]] = []
    for chapter_no in sorted(chapters):
        for para_idx, text in enumerate(chapters[chapter_no]):
            flat.append((chapter_no, para_idx, text))
    texts: list[dict[str, Any]] = []
    continuations: list[dict[str, Any]] = []
    eligible_seen = 0
    for global_idx, (chapter_no, para_idx, text) in enumerate(flat):
        if global_idx % TEXT_STRIDE == TEXT_STRIDE - 1:
            texts.append({
                "id": f"eval-text-{len(texts) + 1:03d}",
                "source": f"chapter-{chapter_no:02d}",
                "paragraph_index": para_idx,
                "text": text,
            })
            continue
        if len(text.split()) < 40:
            continue
        split = _first_sentence_split(text)
        if split is None:
            continue
        if eligible_seen % CONTINUATION_STRIDE == 0:
            prompt, target = split
            continuations.append({
                "id": f"eval-cont-{len(continuations) + 1:03d}",
                "source": f"chapter-{chapter_no:02d}",
                "paragraph_index": para_idx,
                "prompt": prompt,
                "target": target,
            })
        eligible_seen += 1
    return texts, continuations


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(output_dir: Path, archive_bytes: bytes) -> dict[str, Any]:
    """Verify the pinned archive and write evidence + items + provenance."""
    _payloads, evidence = _gacq.payloads_from_archive(archive_bytes, SPEC)
    chapters = _gacq.chapter_paragraphs_from_archive(archive_bytes, SPEC)
    texts, continuations = select_items(chapters)
    evidence_dir = output_dir / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(evidence.items()):
        (evidence_dir / name).write_bytes(data)
    for file_name, items in (("eval_texts.jsonl", texts), ("eval_continuations.jsonl", continuations)):
        content = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in items)
        (output_dir / file_name).write_text(content, encoding="utf-8")
    provenance: dict[str, Any] = {
        "source_repo": SPEC.repo,
        "commit": SPEC.commit,
        "archive_url": SPEC.archive_url,
        "archive_sha256": SPEC.archive_sha256,
        "license_sha256": SPEC.license_sha256,
        "evidence_sha256": {name: _sha256(data) for name, data in sorted(evidence.items())},
        "chapters": {f"chapter-{no:02d}": len(paras) for no, paras in chapters.items()},
        "paragraphs_total": sum(len(p) for p in chapters.values()),
        "selection": {
            "eval_texts": f"every {TEXT_STRIDE}th paragraph in flattened chapter order (global index % {TEXT_STRIDE} == {TEXT_STRIDE - 1})",
            "eval_continuations": (f"every {CONTINUATION_STRIDE}th eligible remaining paragraph "
                                   "(>=40 words, has a sentence boundary with >=5-word prompt and >=10-word target); "
                                   "prompt is the first sentence, target the remainder"),
            "scope": "numbered chapter-*.xhtml paragraphs only (prefatory letters excluded)",
        },
        "counts": {"eval_texts": len(texts), "eval_continuations": len(continuations)},
        "quarantine": "EVAL ONLY: this source must not be added to any training manifest or register.",
    }
    (output_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return provenance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--archive", type=Path, default=None,
                        help="Local pinned archive instead of downloading (still hash-verified).")
    args = parser.parse_args(argv)
    archive_bytes = args.archive.read_bytes() if args.archive else _gacq.fetch_archive(SPEC.archive_url)
    try:
        provenance = build(args.output_dir, archive_bytes)
    except (ValueError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"eval_texts: {provenance['counts']['eval_texts']}")
    print(f"eval_continuations: {provenance['counts']['eval_continuations']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
