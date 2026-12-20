#!/usr/bin/env python3
"""Screen the pinned SGD release into dialogue-only v2 staging files.

No model training is performed. Full conversations are excluded if an utterance
contains email/phone-like content or healthcare/sensitive-topic terminology.
The raw archive remains immutable and is separately hash-verified.
"""
from __future__ import annotations
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "data" / "conversational_acquisition_v2"
RAW = BASE / "raw" / "sgd-e852981ae34990f4358979625854259302feaa78.zip"
EXTRACTED = BASE / "source_extract"
OUT = BASE / "staged"
EXPECTED_ARCHIVE_SHA256 = "19da4aa3159d113a073ae1bce75ae46c290323d73e512df7d58c8e616dc776b9"
CONTACT = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|(?<!\w)(?:\+?\d[\d .()/-]{7,}\d)(?!\w)")
SENSITIVE = re.compile(
    r"\b(?:doctor|medical|health|hospital|clinic|diagnos\w*|disease|therapy|therapist|"
    r"psycholog\w*|psychiatr\w*|counsel\w*|suicid\w*|depress\w*|anxiety|medication|"
    r"prescription|patient|dentist|dental)\w*\b",
    re.I,
)
ATTRIBUTION = "Rastogi, Zang, Sunkara, Gupta, Khaitan et al., Schema-Guided Dialogue Dataset (AAAI 2020); CC BY-SA 4.0; https://github.com/google-research-datasets/dstc8-schema-guided-dialogue"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if sha256(RAW) != EXPECTED_ARCHIVE_SHA256:
        raise SystemExit("Pinned SGD archive hash mismatch; refusing to proceed")
    EXTRACTED.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    marker = EXTRACTED / "dstc8-schema-guided-dialogue-e852981ae34990f4358979625854259302feaa78"
    if not marker.exists():
        with zipfile.ZipFile(RAW) as zf:
            zf.extractall(EXTRACTED)
    manifest = {
        "dataset": "Schema-Guided Dialogue (SGD), base release only",
        "revision": "e852981ae34990f4358979625854259302feaa78",
        "archive_sha256": EXPECTED_ARCHIVE_SHA256,
        "license": "CC BY-SA 4.0 (commercial use permitted subject to license conditions)",
        "attribution": ATTRIBUTION,
        "filter": "Exclude entire conversation if any user/system utterance matches conservative email/phone-like regex or healthcare/sensitive-topic keyword list; output utterance text only; no service_results/DB fields.",
        "source_split_policy": "Preserve official train/dev/test conversation splits; no conversation-level reallocation.",
        "status": "screened_staging_not_training_authorized",
        "splits": {},
    }
    for split in ("train", "dev", "test"):
        source_files = sorted((marker / split).glob("dialogues_*.json"))
        if not source_files:
            raise SystemExit(f"Missing {split} dialogue files")
        accepted = rejected_contact = rejected_sensitive = rejected_both = rejected_structure = 0
        kept_turns = 0
        path = OUT / f"{split}.jsonl"
        with path.open("w", encoding="utf-8") as out:
            for source_file in source_files:
                for dialogue in json.loads(source_file.read_text(encoding="utf-8")):
                    turns = dialogue["turns"]
                    text = " ".join(t.get("utterance", "") for t in turns)
                    contact = bool(CONTACT.search(text))
                    sensitive = bool(SENSITIVE.search(text))
                    if contact or sensitive:
                        if contact and sensitive:
                            rejected_both += 1
                        elif contact:
                            rejected_contact += 1
                        else:
                            rejected_sensitive += 1
                        continue
                    normalized_turns = [
                        {"role": "user" if t["speaker"] == "USER" else "assistant", "text": t["utterance"]}
                        for t in turns if t.get("speaker") in {"USER", "SYSTEM"} and t.get("utterance", "").strip()
                    ]
                    if len(normalized_turns) < 4 or len(normalized_turns) % 2:
                        rejected_structure += 1
                        continue
                    rec = {
                        "id": dialogue["dialogue_id"],
                        "source": "sgd",
                        "split": split,
                        "services": dialogue.get("services", []),
                        "attribution": ATTRIBUTION,
                        "license": "CC BY-SA 4.0",
                        "source_revision": "e852981ae34990f4358979625854259302feaa78",
                        "source_file": source_file.relative_to(marker).as_posix(),
                        "turns": normalized_turns,
                    }
                    out.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
                    accepted += 1
                    kept_turns += len(normalized_turns)
        manifest["splits"][split] = {
            "source_dialogues": sum(len(json.loads(f.read_text(encoding="utf-8"))) for f in source_files),
            "admitted_dialogues": accepted,
            "admitted_turns": kept_turns,
            "excluded_contact_pattern": rejected_contact,
            "excluded_sensitive_topic": rejected_sensitive,
            "excluded_both": rejected_both,
            "excluded_invalid_turn_structure": rejected_structure,
            "jsonl_sha256": sha256(path),
        }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
