"""LoeLM byte-level tokenizer.

This tokenizer uses UTF-8 bytes so it can represent any language without
borrowing a pretrained vocabulary. It is a simple foundation; a learned
subword tokenizer can be introduced after the first training experiments.
"""

from __future__ import annotations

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
                    raise ValueError(
                        "Special tokens cannot be decoded as ordinary text."
                    )
            else:
                raise ValueError(f"Unknown token ID: {token_id}")

        return bytes(byte_values).decode("utf-8", errors="replace")

    def encode_training_text(self, text: str) -> list[int]:
        """Return a sequence marked as one training sample."""
        return self.encode(text, add_bos=True, add_eos=True)
