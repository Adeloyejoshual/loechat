"""Unified configuration for LoeLM V1 — the single primary English model lineage.

All future improvements continue from LoeLM V1 via pretraining, resume, and SFT.
Existing V2/first checkpoints are protected experimental backups and must never be
overwritten or deleted.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
    from ..model import LoeLMConfig
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from model import LoeLMConfig

LOELM_V1_NAME = "LoeLM-V1"

LOELM_ROOT = Path(__file__).resolve().parent.parent

# Protected legacy experimental backups — never overwrite, delete, or train into these.
PROTECTED_CHECKPOINTS: tuple[Path, ...] = (
    (LOELM_ROOT / "checkpoints" / "loelm-en-v2.pt").resolve(),
    (LOELM_ROOT / "checkpoints" / "loelm-en-first.pt").resolve(),
)

# SHA-256 of the protected backups above, recorded when they were preserved.
# The dataset reproducibility tooling verifies these digests without opening
# or modifying the checkpoint files' contents beyond hashing their bytes.
PROTECTED_CHECKPOINT_SHA256: dict[str, str] = {
    "loelm-en-v2.pt": "ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d",
    "loelm-en-first.pt": "ba039bc64713a9b96a9afd3ed3217c5ec05bf254aee0a04bb16d0b080d5e0dff",
}

# Sources explicitly excluded from LoeLM V1 training and tokenizer fitting.
EXCLUDED_SOURCE_SUBSTRINGS: tuple[str, ...] = (
    "taskmaster",
    "sgd",
    "schema-guided",
    "multiwoz",
    "byu",
    "chit-chat",
    "open yap",
    "open_yap",
    "otospeech",
    "basic_english_extension",
    "basic_english_proposed_lessons_review",
)

# Exact ~10M parameter decoder-only Transformer target for LoeLM V1.
# With vocab_size=8192, ctx=512, dim=320, heads=5, layers=6 -> 10,183,680 params.
LOELM_V1_MODEL_CONFIG = LoeLMConfig(
    vocab_size=8192,
    max_sequence_length=512,
    embedding_dimension=320,
    attention_heads=5,
    transformer_layers=6,
    dropout=0.1,
    bias=True,
    pad_token_id=0,
)

# Tiny config strictly for fast CPU smoke tests and unit tests.
LOELM_V1_SMOKE_MODEL_CONFIG = LoeLMConfig(
    vocab_size=512,
    max_sequence_length=64,
    embedding_dimension=64,
    attention_heads=4,
    transformer_layers=2,
    dropout=0.0,
    bias=True,
    pad_token_id=0,
)


@dataclass(frozen=True)
class LoeLMV1Config:
    """Complete training defaults for LoeLM V1 on Google Colab GPU."""

    model_name: str = LOELM_V1_NAME
    vocab_size: int = 8192
    max_sequence_length: int = 512
    embedding_dimension: int = 320
    attention_heads: int = 5
    transformer_layers: int = 6
    dropout: float = 0.1
    bias: bool = True
    pad_token_id: int = 0

    # Optimization & Colab GPU defaults
    micro_batch_size: int = 8
    gradient_accumulation_steps: int = 4  # effective batch size = 32 sequences (16,384 tokens/step)
    max_steps: int = 20_000
    learning_rate: float = 3e-4
    min_lr_ratio: float = 0.1
    weight_decay: float = 0.1
    beta1: float = 0.9
    beta2: float = 0.95
    warmup_steps: int = 500
    grad_clip_norm: float = 1.0
    precision: str = "auto"  # "auto" (bf16 if supported, else fp16 on CUDA, else fp32), "bf16", "fp16", "fp32"

    # Evaluation & persistence
    eval_interval: int = 250
    eval_batches: int = 20
    save_interval: int = 500
    log_interval: int = 25
    seed: int = 1337

    def to_model_config(self) -> LoeLMConfig:
        return LoeLMConfig(
            vocab_size=self.vocab_size,
            max_sequence_length=self.max_sequence_length,
            embedding_dimension=self.embedding_dimension,
            attention_heads=self.attention_heads,
            transformer_layers=self.transformer_layers,
            dropout=self.dropout,
            bias=self.bias,
            pad_token_id=self.pad_token_id,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


LOELM_V1_TRAINING_DEFAULTS = LoeLMV1Config()


def assert_not_protected_checkpoint(path: Path) -> Path:
    """Fail closed if a target path points at a protected legacy checkpoint."""
    resolved = path.expanduser().resolve()
    for protected in PROTECTED_CHECKPOINTS:
        if resolved == protected:
            raise ValueError(
                f"Refusing to modify protected backup checkpoint: {resolved}"
            )
    return resolved


def is_excluded_source(text: str) -> str | None:
    """Return the matched excluded-source substring, or None if permitted."""
    lowered = text.lower()
    for needle in EXCLUDED_SOURCE_SUBSTRINGS:
        if needle in lowered:
            return needle
    return None
