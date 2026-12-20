"""Fail-closed path checks for selecting an inference checkpoint."""
from pathlib import Path
from typing import Any


def require_output_under(root: Path, output: Path) -> Path:
    """Resolve an output path and require it to stay inside an isolated directory."""
    resolved_root = root.expanduser().resolve()
    resolved_output = output.expanduser().resolve()
    if resolved_output == resolved_root or not resolved_output.is_relative_to(resolved_root):
        raise ValueError(f"Output must be stored under the isolated run directory {resolved_root}.")
    if resolved_output.suffix.lower() != ".pt":
        raise ValueError("Experimental output must use the .pt checkpoint extension.")
    return resolved_output


def reject_experimental_checkpoint(metadata: Any) -> None:
    """Prevent experiment-only training artifacts from entering the inference service."""
    if not isinstance(metadata, dict):
        raise RuntimeError("LoeLM checkpoint metadata is invalid.")
    if metadata.get("experimental_only") is True:
        raise RuntimeError(
            "Experimental-only LoeLM checkpoints cannot be loaded by the inference service."
        )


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
