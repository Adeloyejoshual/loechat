"""Guards preventing repository-owned evaluation cases from entering training."""
from __future__ import annotations

from pathlib import Path

EVALUATION_ROOT = (Path(__file__).resolve().parent / "evaluation").resolve()


def reject_evaluation_training_input(path: Path, role: str = "training input") -> None:
    resolved = path.expanduser().resolve()
    if resolved == EVALUATION_ROOT or resolved.is_relative_to(EVALUATION_ROOT):
        raise ValueError(
            f"Refusing {role} inside the frozen evaluation set: {resolved}. "
            "Evaluation prompts must remain independent of training data."
        )
