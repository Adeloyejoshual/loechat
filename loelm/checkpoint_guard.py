"""Fail-closed path checks for selecting an inference checkpoint."""
from pathlib import Path


def require_pt_checkpoint(path: Path | None) -> Path:
    if path is None:
        raise RuntimeError(
            "LOELM_CHECKPOINT_PATH must explicitly select a research checkpoint; "
            "no LoeLM checkpoint has passed the conversation-quality deployment gate."
        )
    candidate = path.expanduser()
    if candidate.suffix.lower() != ".pt":
        raise RuntimeError(
            "LOELM_CHECKPOINT_PATH must point to a LoeLM .pt checkpoint file; "
            "dataset, manifest, and review files are not checkpoints."
        )
    if not candidate.is_file():
        raise RuntimeError(f"LoeLM checkpoint not found at: {candidate}")
    return candidate
