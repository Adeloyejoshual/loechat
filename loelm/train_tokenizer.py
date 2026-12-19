"""Train a LoeLM byte-level BPE vocabulary from local approved text only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .bpe_tokenizer import train_bpe_tokenizer
except ImportError:
    from bpe_tokenizer import train_bpe_tokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True,
                        help="Approved training text; do not pass validation or test text.")
    parser.add_argument("--output", type=Path, required=True,
                        help="Destination tokenizer JSON file.")
    parser.add_argument("--vocab-size", type=int, default=2048)
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument(
        "--split-digits",
        action="store_true",
        help="Split every ASCII digit 0-9 into an individual token for consistent arithmetic.",
    )
    args = parser.parse_args()
    try:
        report = train_bpe_tokenizer(
            args.data,
            args.output,
            args.vocab_size,
            args.min_frequency,
            split_digits=args.split_digits,
        )
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM tokenizer training error: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
