"""Read V1 training state without unrestricted pickle deserialization."""
import hashlib
import re
import secrets
import tempfile
from pathlib import Path
from typing import Any

import torch


COLAB_DRIVE_ROOT = Path("/content/drive")


def load_training_checkpoint(path: Path, expected_sha256: str | None = None) -> dict[str, Any]:
    # V1 writers store only tensors and built-in containers/scalars, including RNG
    # and optimizer state. Never retry with unrestricted pickle on failure.
    if expected_sha256 is None:
        if path.absolute().is_relative_to(COLAB_DRIVE_ROOT) or path.resolve().is_relative_to(COLAB_DRIVE_ROOT):
            raise ValueError("Google Drive checkpoint requires an independently trusted SHA-256 digest.")
        checkpoint = torch.load(path, weights_only=True, map_location="cpu")
    else:
        expected = expected_sha256.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Expected a 64-character hex SHA-256 digest.")
        # Load precisely the bytes checked, even if a Drive file is replaced or
        # modified in place. Avoid a second checkpoint-sized allocation in RAM.
        digest = hashlib.sha256()
        with tempfile.TemporaryFile() as snapshot:
            with path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    snapshot.write(chunk)
            if not secrets.compare_digest(digest.hexdigest(), expected):
                raise ValueError("Checkpoint SHA-256 mismatch.")
            snapshot.seek(0)
            checkpoint = torch.load(snapshot, weights_only=True, map_location="cpu")
    if not isinstance(checkpoint, dict):
        raise ValueError("Expected a checkpoint dictionary.")
    return checkpoint
