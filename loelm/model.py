"""LoeLM: a small decoder-only Transformer language model.

All parameters are initialized from scratch. This module loads no pretrained
weights and makes no external API calls.

Expected training convention:
    input_ids:  [batch, sequence_length]
    target_ids: [batch, sequence_length]

At each position, the model predicts the token at the corresponding target
position. For next-token training, pass input_ids=tokens[:, :-1] and
target_ids=tokens[:, 1:].
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import torch
from torch import nn
from torch.nn import functional as F

try:
    from .tokenizer import PAD_TOKEN_ID, VOCAB_SIZE
except ImportError:
    # Also support unittest discovery with -s loelm, which imports model
    # as a top-level module rather than as loelm.model.
    from tokenizer import PAD_TOKEN_ID, VOCAB_SIZE


@dataclass
class LoeLMConfig:
    """Configuration for a compact LoeLM decoder-only Transformer."""

    vocab_size: int = VOCAB_SIZE
    max_sequence_length: int = 256
    embedding_dimension: int = 128
    attention_heads: int = 4
    transformer_layers: int = 4
    dropout: float = 0.1
    bias: bool = True
    pad_token_id: int = PAD_TOKEN_ID

    def __post_init__(self) -> None:
        if self.vocab_size <= 0:
            raise ValueError("vocab_size must be positive")
        if self.max_sequence_length <= 0:
            raise ValueError("max_sequence_length must be positive")
        if self.embedding_dimension <= 0:
            raise ValueError("embedding_dimension must be positive")
        if self.attention_heads <= 0:
            raise ValueError("attention_heads must be positive")
        if self.embedding_dimension % self.attention_heads != 0:
            raise ValueError(
                "embedding_dimension must be divisible by attention_heads"
            )
        if self.transformer_layers <= 0:
            raise ValueError("transformer_layers must be positive")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in the range [0, 1)")
        if not 0 <= self.pad_token_id < self.vocab_size:
            raise ValueError("pad_token_id must be a valid vocabulary ID")


class CausalSelfAttention(nn.Module):
    """Multi-head self-attention that cannot look at future tokens."""

    def __init__(self, config: LoeLMConfig) -> None:
        super().__init__()
        self.attention = nn.MultiheadAttention(
            embed_dim=config.embedding_dimension,
            num_heads=config.attention_heads,
            dropout=config.dropout,
            bias=config.bias,
            batch_first=True,
        )
        self.residual_dropout = nn.Dropout(config.dropout)

    def forward(self, hidden_states: torch.Tensor) -> torch.Tensor:
        sequence_length = hidden_states.size(1)
        causal_mask = torch.triu(
            torch.ones(
                sequence_length,
                sequence_length,
                dtype=torch.bool,
                device=hidden_states.device,
            ),
            diagonal=1,
        )
        attended, _ = self.attention(
            hidden_states,
            hidden_states,
            hidden_states,
            attn_mask=causal_mask,
            need_weights=False,
            is_causal=True,
        )
        return self.residual_dropout(attended)


class FeedForward(nn.Module):
    """Position-wise feed-forward network used by each Transformer block."""

    def __init__(self, config: LoeLMConfig) -> None:
        super().__init__()
        inner_dimension = 4 * config.embedding_dimension
        self.network = nn.Sequential(
            nn.Linear(
                config.embedding_dimension,
                inner_dimension,
                bias=config.bias,
            ),
            nn.GELU(),
            nn.Linear(
                inner_dimension,
                config.embedding_dimension,
                bias=config.bias,
            ),
            nn.Dropout(config.dropout),
        )

    def forward(self, hidden_states: torch.Tensor) -> torch.Tensor:
        return self.network(hidden_states)


class TransformerBlock(nn.Module):
    """Pre-normalized Transformer block with residual connections."""

    def __init__(self, config: LoeLMConfig) -> None:
        super().__init__()
        self.attention_norm = nn.LayerNorm(config.embedding_dimension)
        self.attention = CausalSelfAttention(config)
        self.feed_forward_norm = nn.LayerNorm(config.embedding_dimension)
        self.feed_forward = FeedForward(config)

    def forward(self, hidden_states: torch.Tensor) -> torch.Tensor:
        hidden_states = hidden_states + self.attention(
            self.attention_norm(hidden_states)
        )
        hidden_states = hidden_states + self.feed_forward(
            self.feed_forward_norm(hidden_states)
        )
        return hidden_states


class LoeLM(nn.Module):
    """A trainable, randomly initialized causal language model."""

    def __init__(self, config: LoeLMConfig | None = None) -> None:
        super().__init__()
        self.config = config or LoeLMConfig()

        self.token_embedding = nn.Embedding(
            self.config.vocab_size,
            self.config.embedding_dimension,
        )
        self.position_embedding = nn.Embedding(
            self.config.max_sequence_length,
            self.config.embedding_dimension,
        )
        self.embedding_dropout = nn.Dropout(self.config.dropout)
        self.blocks = nn.ModuleList(
            TransformerBlock(self.config)
            for _ in range(self.config.transformer_layers)
        )
        self.final_norm = nn.LayerNorm(self.config.embedding_dimension)
        self.language_head = nn.Linear(
            self.config.embedding_dimension,
            self.config.vocab_size,
            bias=False,
        )

        # Weight tying reduces parameters and connects input/output token
        # representations, a common language-model design.
        self.language_head.weight = self.token_embedding.weight
        self.apply(self._initialize_weights)

    @staticmethod
    def _initialize_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.LayerNorm):
            nn.init.ones_(module.weight)
            nn.init.zeros_(module.bias)

    def forward(
        self,
        input_ids: torch.Tensor,
        target_ids: torch.Tensor | None = None,
        loss_mask: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor | None]:
        """Return logits and optional next-token loss, optionally masked to answer tokens."""
        if input_ids.ndim != 2:
            raise ValueError("input_ids must have shape [batch, sequence_length]")
        if input_ids.dtype not in (torch.int32, torch.int64):
            raise TypeError("input_ids must contain integer token IDs")

        batch_size, sequence_length = input_ids.shape
        if batch_size == 0 or sequence_length == 0:
            raise ValueError("input_ids cannot have an empty batch or sequence")
        if sequence_length > self.config.max_sequence_length:
            raise ValueError(
                "input sequence exceeds max_sequence_length "
                f"({sequence_length} > {self.config.max_sequence_length})"
            )
        if torch.any(input_ids < 0) or torch.any(
            input_ids >= self.config.vocab_size
        ):
            raise ValueError("input_ids contains an ID outside the vocabulary")

        positions = torch.arange(
            sequence_length,
            device=input_ids.device,
        ).unsqueeze(0)

        hidden_states = self.token_embedding(input_ids)
        hidden_states = hidden_states + self.position_embedding(positions)
        hidden_states = self.embedding_dropout(hidden_states)

        for block in self.blocks:
            hidden_states = block(hidden_states)

        logits = self.language_head(self.final_norm(hidden_states))
        loss = None

        if target_ids is not None:
            if target_ids.shape != input_ids.shape:
                raise ValueError("target_ids must have the same shape as input_ids")
            if target_ids.dtype not in (torch.int32, torch.int64):
                raise TypeError("target_ids must contain integer token IDs")
            if torch.any(target_ids < 0) or torch.any(
                target_ids >= self.config.vocab_size
            ):
                raise ValueError("target_ids contains an ID outside the vocabulary")

            if loss_mask is None:
                loss = F.cross_entropy(
                    logits.reshape(-1, self.config.vocab_size),
                    target_ids.reshape(-1),
                    ignore_index=self.config.pad_token_id,
                )
            else:
                if loss_mask.shape != target_ids.shape:
                    raise ValueError("loss_mask must have the same shape as target_ids")
                if loss_mask.dtype not in (torch.bool, torch.float16, torch.float32, torch.float64):
                    raise TypeError("loss_mask must be boolean or floating point")
                weights = loss_mask.to(device=logits.device, dtype=logits.dtype)
                if torch.any(weights < 0) or not torch.isfinite(weights).all():
                    raise ValueError("loss_mask weights must be finite and non-negative")
                weights = weights * target_ids.ne(self.config.pad_token_id)
                denominator = weights.sum()
                if denominator <= 0:
                    raise ValueError("loss_mask must select at least one non-padding target")
                per_token_loss = F.cross_entropy(
                    logits.reshape(-1, self.config.vocab_size),
                    target_ids.reshape(-1),
                    ignore_index=self.config.pad_token_id,
                    reduction="none",
                ).reshape_as(target_ids)
                loss = (per_token_loss * weights).sum() / denominator

        elif loss_mask is not None:
            raise ValueError("loss_mask requires target_ids")

        return {"logits": logits, "loss": loss}

    @torch.no_grad()
    def generate(
        self,
        input_ids: torch.Tensor,
        *,
        max_new_tokens: int = 50,
        temperature: float = 1.0,
        top_k: int | None = 50,
        eos_token_id: int | None = None,
        min_new_tokens: int = 0,
    ) -> torch.Tensor:
        """Generate tokens autoregressively from a prompt.

        This is a basic sampling implementation for initial experiments.
        It is not a production inference engine.
        """
        if input_ids.ndim != 2 or input_ids.shape[1] == 0:
            raise ValueError("input_ids must be a non-empty 2D tensor")
        if max_new_tokens < 0:
            raise ValueError("max_new_tokens cannot be negative")
        if min_new_tokens < 0 or min_new_tokens > max_new_tokens:
            raise ValueError("min_new_tokens must be between zero and max_new_tokens")
        if temperature <= 0:
            raise ValueError("temperature must be greater than zero")
        if top_k is not None and top_k <= 0:
            raise ValueError("top_k must be positive or None")

        was_training = self.training
        self.eval()
        generated = input_ids

        try:
            for generated_count in range(max_new_tokens):
                context = generated[:, -self.config.max_sequence_length :]
                logits = self(context)["logits"]
                next_token_logits = logits[:, -1, :] / temperature

                if eos_token_id is not None and generated_count < min_new_tokens:
                    next_token_logits[:, eos_token_id] = float("-inf")

                if top_k is not None:
                    k = min(top_k, next_token_logits.size(-1))
                    threshold = torch.topk(next_token_logits, k).values[:, -1]
                    next_token_logits = next_token_logits.masked_fill(
                        next_token_logits < threshold.unsqueeze(-1),
                        float("-inf"),
                    )

                probabilities = F.softmax(next_token_logits, dim=-1)
                next_token = torch.multinomial(probabilities, num_samples=1)
                generated = torch.cat((generated, next_token), dim=1)

                if eos_token_id is not None and torch.all(
                    next_token.squeeze(-1) == eos_token_id
                ):
                    break
        finally:
            self.train(was_training)

        return generated

    def count_parameters(self, trainable_only: bool = True) -> int:
        """Count model parameters."""
        return sum(
            parameter.numel()
            for parameter in self.parameters()
            if not trainable_only or parameter.requires_grad
        )

    def save_checkpoint(self, path: str) -> None:
        """Save model configuration and weights to a local checkpoint."""
        torch.save(
            {
                "model_type": "LoeLM",
                "config": asdict(self.config),
                "model_state_dict": self.state_dict(),
            },
            path,
        )

    @classmethod
    def from_checkpoint(
        cls,
        path: str,
        *,
        map_location: str | torch.device = "cpu",
    ) -> "LoeLM":
        """Restore a LoeLM checkpoint created by save_checkpoint."""
        checkpoint: dict[str, Any] = torch.load(
            path,
            map_location=map_location,
            weights_only=True,
        )
        if checkpoint.get("model_type") != "LoeLM":
            raise ValueError("The checkpoint is not a LoeLM checkpoint")

        model = cls(LoeLMConfig(**checkpoint["config"]))
        model.load_state_dict(checkpoint["model_state_dict"])
        return model
