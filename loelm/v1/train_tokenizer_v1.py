"""Train the LoeLM V1 byte-level BPE tokenizer (8,192 vocab, User:/Assistant: markers).

Reuses loelm.bpe_tokenizer.train_bpe_tokenizer directly and refuses evaluation
or experimental-only inputs.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from bpe_tokenizer import LoeLMBPETokenizer, train_bpe_tokenizer
from v1.prepared_inputs import verified_splits


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--train-text",
        type=Path,
        required=True,
        help="Deduplicated, rights-approved UTF-8 training split text (never val/test).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("loelm/artifacts/v1/tokenizer-8192.json"),
        help="Destination JSON path for the trained LoeLM V1 tokenizer.",
    )
    parser.add_argument("--expected-report-sha256", required=True, help="Trusted preparation report digest.")
    parser.add_argument("--vocab-size", type=int, default=8192)
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument(
        "--split-digits",
        action="store_true",
        help="Split ASCII digits 0-9 into individual tokens.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    # The BPE library consumes a file path. Give it only the bytes we verified,
    # not a shared Drive pathname that can change after the hash check.
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "train.txt"
        snapshot.write_bytes(verified_splits({"train": args.train_text}, args.expected_report_sha256)["train"])
        report = train_bpe_tokenizer(snapshot, args.output, vocab_size=args.vocab_size,
                                     min_frequency=args.min_frequency, split_digits=args.split_digits)
    report["preparation_report_sha256"] = args.expected_report_sha256.strip().lower()

    # Extra V1 verification: role markers and EOS must exist as dedicated tokens.
    tok = LoeLMBPETokenizer.from_file(args.output)
    if tok.user_token_id is None or tok.assistant_token_id is None:
        raise RuntimeError("Trained tokenizer is missing User:/Assistant: role tokens.")
    report["user_token_id"] = tok.user_token_id
    report["assistant_token_id"] = tok.assistant_token_id

    meta_path = args.output.with_suffix(".metadata.json")
    meta_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
