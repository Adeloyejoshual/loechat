"""Byte-level UTF-8 tokenizer and tokenizer checkpoint compatibility helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

PAD_TOKEN_ID = 256
BOS_TOKEN_ID = 257
EOS_TOKEN_ID = 258
VOCAB_SIZE = 259


class LoeLMTokenizer:
    """Encode text as UTF-8 byte IDs with three reserved special tokens."""

    pad_token_id = PAD_TOKEN_ID
    bos_token_id = BOS_TOKEN_ID
    eos_token_id = EOS_TOKEN_ID
    vocab_size = VOCAB_SIZE

    def encode(
        self,
        text: str,
        *,
        add_bos: bool = False,
        add_eos: bool = False,
    ) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        token_ids = list(text.encode("utf-8"))

        if add_bos:
            token_ids.insert(0, BOS_TOKEN_ID)
        if add_eos:
            token_ids.append(EOS_TOKEN_ID)

        return token_ids

    def decode(
        self,
        token_ids: list[int],
        *,
        skip_special_tokens: bool = True,
    ) -> str:
        byte_values = []

        for token_id in token_ids:
            if not isinstance(token_id, int):
                raise TypeError("token IDs must be integers")

            if 0 <= token_id <= 255:
                byte_values.append(token_id)
            elif token_id in (PAD_TOKEN_ID, BOS_TOKEN_ID, EOS_TOKEN_ID):
                if not skip_special_tokens:
                    raise ValueError("Special tokens cannot be decoded as ordinary text.")
            else:
                raise ValueError(f"Unknown token ID: {token_id}")

        return bytes(byte_values).decode("utf-8", errors="replace")

    def encode_training_text(self, text: str) -> list[int]:
        return self.encode(text, add_bos=True, add_eos=True)

    def checkpoint_config(self) -> dict[str, str]:
        return {"type": "byte"}


def tokenizer_from_config(config: dict[str, Any] | None = None,
                          tokenizer_path: Path | None = None):
    """Restore a local tokenizer by file or checkpoint metadata; default to byte v1."""
    if tokenizer_path is not None:
        try:
            from .bpe_tokenizer import LoeLMBPETokenizer
        except ImportError:
            from bpe_tokenizer import LoeLMBPETokenizer
        return LoeLMBPETokenizer.from_file(tokenizer_path)
    if config is None or config.get("type", "byte") == "byte":
        return LoeLMTokenizer()
    if config.get("type") == "bpe" and isinstance(config.get("serialized"), str):
        try:
            from .bpe_tokenizer import LoeLMBPETokenizer
        except ImportError:
            from bpe_tokenizer import LoeLMBPETokenizer
        return LoeLMBPETokenizer.from_json(config["serialized"])
    raise ValueError("Checkpoint has an unsupported or invalid tokenizer configuration.")


def tokenizer_from_checkpoint(checkpoint_path: Path):
    """Load the checkpoint's bundled tokenizer, retaining byte-checkpoint compatibility."""
    import torch

    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    return tokenizer_from_config(checkpoint.get("tokenizer_config"))
