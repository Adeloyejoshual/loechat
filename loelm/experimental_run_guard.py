"""Argument guards for the single-document experimental trainer."""
from __future__ import annotations

from pathlib import Path


def validate_experimental_run_options(
    *,
    init_checkpoint: Path | None,
    validation_data: Path | None,
    tokenizer: Path | None,
) -> None:
    """Disallow undeclared data, tokenizer, or warm-start sources in this experiment."""
    if init_checkpoint is not None:
        raise ValueError(
            "Experimental runs start from random weights; warm-starting any checkpoint is disabled."
        )
    if validation_data is not None:
        raise ValueError(
            "This authorization covers only the pinned training document; extra validation corpora are not allowed here."
        )
    if tokenizer is not None:
        raise ValueError(
            "This authorization does not cover external/tokenizer-training data; use the default byte tokenizer."
        )
