"""Guards preventing repository-owned evaluation cases from entering training."""
from __future__ import annotations

from pathlib import Path

LOELM_ROOT = Path(__file__).resolve().parent
EVALUATION_ROOT = (LOELM_ROOT / "evaluation").resolve()
EXPERIMENTAL_DATA_ROOT = (LOELM_ROOT / "data" / "experimental").resolve()
EXPERIMENTAL_RUN_ROOT = (LOELM_ROOT / "experimental_runs").resolve()


def reject_evaluation_training_input(path: Path, role: str = "training input") -> None:
    resolved = path.expanduser().resolve()
    if resolved == EVALUATION_ROOT or resolved.is_relative_to(EVALUATION_ROOT):
        raise ValueError(
            f"Refusing {role} inside the frozen evaluation set: {resolved}. "
            "Evaluation prompts must remain independent of training data."
        )


def reject_experimental_training_input(path: Path, role: str = "production training input") -> None:
    """Keep experimental data and outputs out of production training/fine-tuning."""
    resolved = path.expanduser().resolve()
    for root in (EXPERIMENTAL_DATA_ROOT, EXPERIMENTAL_RUN_ROOT):
        if resolved == root or resolved.is_relative_to(root):
            raise ValueError(
                f"Refusing {role} inside an experimental-only directory: {resolved}. "
                "Use the explicit experimental trainer; its artifacts are not production inputs."
            )
