"""Trainable byte-level BPE tokenization for LoeLM (no pretrained vocabulary)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

try:
    from .data_isolation import reject_experimental_training_input
except ImportError:
    from data_isolation import reject_experimental_training_input

PAD_TOKEN = "<|pad|>"
BOS_TOKEN = "<|bos|>"
EOS_TOKEN = "<|eos|>"
USER_TOKEN = "User:"
ASSISTANT_TOKEN = "Assistant:"
SPECIAL_TOKENS = [PAD_TOKEN, BOS_TOKEN, EOS_TOKEN, USER_TOKEN, ASSISTANT_TOKEN]


class LoeLMBPETokenizer:
    """A byte-level BPE tokenizer trained only on LoeLM's local corpus."""

    def __init__(self, tokenizer: Tokenizer) -> None:
        self.tokenizer = tokenizer
        self.pad_token_id = self._required_id(PAD_TOKEN)
        self.bos_token_id = self._required_id(BOS_TOKEN)
        self.eos_token_id = self._required_id(EOS_TOKEN)
        # Legacy BPE checkpoints may predate role markers; keep them loadable.
        self.user_token_id = self.tokenizer.token_to_id(USER_TOKEN)
        self.assistant_token_id = self.tokenizer.token_to_id(ASSISTANT_TOKEN)
        self.vocab_size = self.tokenizer.get_vocab_size()

    def _required_id(self, token: str) -> int:
        token_id = self.tokenizer.token_to_id(token)
        if token_id is None:
            raise ValueError(f"BPE tokenizer is missing special token {token}.")
        return token_id

    @classmethod
    def from_file(cls, path: str | Path) -> "LoeLMBPETokenizer":
        return cls(Tokenizer.from_file(str(path)))

    @classmethod
    def from_json(cls, serialized: str) -> "LoeLMBPETokenizer":
        return cls(Tokenizer.from_str(serialized))

    def to_json(self) -> str:
        return self.tokenizer.to_str()

    def checkpoint_config(self) -> dict[str, str]:
        return {"type": "bpe", "serialized": self.to_json()}

    def encode(self, text: str, *, add_bos: bool = False,
               add_eos: bool = False) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        ids = self.tokenizer.encode(text, add_special_tokens=False).ids
        if add_bos:
            ids.insert(0, self.bos_token_id)
        if add_eos:
            ids.append(self.eos_token_id)
        return ids

    def encode_training_text(self, text: str) -> list[int]:
        return self.encode(text, add_bos=True, add_eos=True)

    def decode(self, token_ids: list[int], *,
               skip_special_tokens: bool = True) -> str:
        if any(not isinstance(token_id, int) for token_id in token_ids):
            raise TypeError("token IDs must be integers")
        # Role delimiters are structural text and must survive normal decoding;
        # only PAD/BOS/EOS are omitted by default.
        if skip_special_tokens:
            token_ids = [token_id for token_id in token_ids
                         if token_id not in (self.pad_token_id, self.bos_token_id, self.eos_token_id)]
        return self.tokenizer.decode(token_ids, skip_special_tokens=False)

    def save(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        self.tokenizer.save(str(destination), pretty=True)


def train_bpe_tokenizer(corpus_path: Path, output_path: Path,
                        vocab_size: int = 2048, min_frequency: int = 2,
                        split_digits: bool = False) -> dict[str, Any]:
    reject_experimental_training_input(corpus_path, "production tokenizer-training corpus")
    if not corpus_path.is_file():
        raise FileNotFoundError(f"Tokenizer training corpus was not found: {corpus_path}")
    if vocab_size < 300:
        raise ValueError("BPE vocab_size must be at least 300 (bytes plus special tokens).")
    if min_frequency < 1:
        raise ValueError("min_frequency must be positive.")
    if not corpus_path.stat().st_size:
        raise ValueError("Tokenizer training corpus is empty.")

    tokenizer = Tokenizer(models.BPE(unk_token=None))
    if split_digits:
        tokenizer.pre_tokenizer = pre_tokenizers.Sequence([
            pre_tokenizers.Digits(individual_digits=True),
            pre_tokenizers.ByteLevel(add_prefix_space=False),
        ])
    else:
        tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=vocab_size,
        min_frequency=min_frequency,
        special_tokens=SPECIAL_TOKENS,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=False,
    )
    tokenizer.train([str(corpus_path)], trainer=trainer)
    result = LoeLMBPETokenizer(tokenizer)
    result.save(output_path)

    sample = "LoeLM learns from its own approved corpus: Café, naïve, résumé. 47 + 85 = 132."
    encoded = result.encode(sample)
    if result.decode(encoded) != sample:
        raise RuntimeError("New BPE tokenizer failed its Unicode round-trip check.")
    return {
        "tokenizer": str(output_path),
        "vocab_size": result.vocab_size,
        "split_digits": split_digits,
        "pad_token_id": result.pad_token_id,
        "bos_token_id": result.bos_token_id,
        "eos_token_id": result.eos_token_id,
        "training_bytes": corpus_path.stat().st_size,
        "sample_utf8_bytes": len(sample.encode("utf-8")),
        "sample_tokens": len(encoded),
        "sample_compression_ratio": len(encoded) / len(sample.encode("utf-8")),
    }
