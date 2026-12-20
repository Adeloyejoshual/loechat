"""Train LoeLM from a plain-text corpus using randomly initialized weights.

Example:
    python -m loelm.train --data loelm/data/training.txt --steps 200

This is an educational, small-model training loop. It is not intended for
large-scale pretraining or production serving.
"""

from __future__ import annotations

import argparse
import math
import random
import time
from pathlib import Path
from typing import Any

import torch

try:
    from .checkpoint_guard import reject_experimental_checkpoint, require_output_under
    from .data_isolation import reject_evaluation_training_input, reject_experimental_training_input
    from .model import LoeLM, LoeLMConfig
    from .run_metadata import repository_revision, sha256_file
    from .tokenizer import LoeLMTokenizer, tokenizer_from_config
    from .validate_english_manifest import validate_english_manifest
except ImportError:
    from checkpoint_guard import reject_experimental_checkpoint, require_output_under
    from data_isolation import reject_evaluation_training_input, reject_experimental_training_input
    from model import LoeLM, LoeLMConfig
    from run_metadata import repository_revision, sha256_file
    from tokenizer import LoeLMTokenizer, tokenizer_from_config
    from validate_english_manifest import validate_english_manifest


def parse_args(
    *,
    default_output: Path = Path("loelm/checkpoints/loelm-small.pt"),
    default_manifest: Path | None = None,
    manifest_help: str = "Required fail-closed, document-level rights-eligible CSV manifest for --data.",
    default_sequence_length: int = 128,
) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the LoeLM language model.")
    parser.add_argument("--data", type=Path, required=True, help="UTF-8 plain-text training corpus.")
    parser.add_argument("--validation-data", type=Path,
                        help="Optional separate document-disjoint validation corpus; skips the 90/10 internal split.")
    parser.add_argument("--data-manifest", type=Path, default=default_manifest,
                        required=default_manifest is None, help=manifest_help)
    parser.add_argument("--tokenizer", type=Path,
                        help="Optional LoeLM-trained BPE tokenizer JSON; defaults to byte tokens.")
    parser.add_argument("--output", type=Path, default=default_output)
    parser.add_argument(
        "--init-checkpoint", type=Path,
        help="Optional LoeLM checkpoint to warm-start from (uses a fresh optimizer).",
    )
    parser.add_argument("--steps", type=int, default=200,
                        help="Number of additional optimizer steps in this run.")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--sequence-length", type=int, default=default_sequence_length)
    parser.add_argument("--embedding-dimension", type=int, default=64)
    parser.add_argument("--attention-heads", type=int, default=4)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--warmup-steps", type=int, default=0)
    parser.add_argument("--cosine-lr", action="store_true",
                        help="Decay learning rate with a cosine schedule to min-lr-ratio * learning-rate.")
    parser.add_argument("--min-lr-ratio", type=float, default=0.1)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--eval-interval", type=int, default=50)
    parser.add_argument("--eval-batches", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    return parser.parse_args()


def choose_device(requested: str) -> torch.device:
    if requested == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested, but no CUDA-enabled GPU is available.")
    return torch.device(requested)


def load_token_data(path: Path, tokenizer: Any) -> torch.Tensor:
    if not path.is_file():
        raise FileNotFoundError(f"Training text file was not found: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("The training text file is empty.")
    token_ids = tokenizer.encode_training_text(text)
    return torch.tensor(token_ids, dtype=torch.long)


def split_data(
    token_data: torch.Tensor,
    sequence_length: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Make a chronological 90/10 split with enough tokens for both sets."""
    split_at = int(token_data.numel() * 0.9)
    train_data = token_data[:split_at]
    validation_data = token_data[split_at:]

    if train_data.numel() <= sequence_length or validation_data.numel() <= sequence_length:
        minimum_tokens = sequence_length * 10 + 1
        raise ValueError(
            f"The corpus is too small for a 90/10 split with sequence length "
            f"{sequence_length}. Provide roughly {minimum_tokens:,} tokens or "
            "reduce --sequence-length."
        )

    return train_data, validation_data


def get_batch(
    data: torch.Tensor,
    batch_size: int,
    sequence_length: int,
    device: torch.device,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Sample contiguous token windows and their one-token-shifted targets."""
    if data.numel() <= sequence_length:
        raise ValueError("Dataset must contain more tokens than sequence_length.")

    starts = torch.randint(
        low=0,
        high=data.numel() - sequence_length,
        size=(batch_size,),
    )
    inputs = torch.stack([data[start : start + sequence_length] for start in starts])
    targets = torch.stack(
        [data[start + 1 : start + sequence_length + 1] for start in starts]
    )
    return inputs.to(device), targets.to(device)


@torch.no_grad()
def estimate_loss(
    model: LoeLM,
    train_data: torch.Tensor,
    validation_data: torch.Tensor,
    *,
    batch_size: int,
    sequence_length: int,
    batches: int,
    device: torch.device,
) -> dict[str, float]:
    """Estimate average train and validation loss without updating weights."""
    was_training = model.training
    model.eval()
    results: dict[str, float] = {}

    try:
        for name, dataset in (
            ("train", train_data),
            ("validation", validation_data),
        ):
            losses = []
            for _ in range(batches):
                inputs, targets = get_batch(
                    dataset,
                    batch_size,
                    sequence_length,
                    device,
                )
                output = model(inputs, targets)
                loss = output["loss"]
                if loss is None or not torch.isfinite(loss):
                    raise RuntimeError(f"Non-finite {name} loss encountered.")
                losses.append(float(loss.item()))
            results[name] = sum(losses) / len(losses)
    finally:
        model.train(was_training)

    return results


def build_optimizer(
    model: LoeLM,
    *,
    learning_rate: float,
    weight_decay: float,
) -> torch.optim.AdamW:
    """Apply weight decay only to matrix weights, not biases or LayerNorm parameters."""
    decay_params = []
    no_decay_params = []
    seen: set[int] = set()
    for name, parameter in model.named_parameters():
        if not parameter.requires_grad or id(parameter) in seen:
            continue
        seen.add(id(parameter))
        if parameter.ndim >= 2 and not name.endswith("bias"):
            decay_params.append(parameter)
        else:
            no_decay_params.append(parameter)
    groups = [
        {"params": decay_params, "weight_decay": weight_decay},
        {"params": no_decay_params, "weight_decay": 0.0},
    ]
    return torch.optim.AdamW(groups, lr=learning_rate, betas=(0.9, 0.95))


def get_scheduled_lr(
    step: int,
    total_steps: int,
    base_lr: float,
    *,
    warmup_steps: int = 0,
    cosine_lr: bool = False,
    min_lr_ratio: float = 0.1,
) -> float:
    """Compute step learning rate (1-indexed step) with optional linear warmup and cosine decay."""
    if warmup_steps > 0 and step <= warmup_steps:
        return base_lr * (step / warmup_steps)
    if not cosine_lr:
        return base_lr
    if total_steps <= warmup_steps:
        return base_lr
    progress = (step - warmup_steps) / max(1, total_steps - warmup_steps)
    progress = min(1.0, max(0.0, progress))
    cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
    min_lr = base_lr * min_lr_ratio
    return min_lr + (base_lr - min_lr) * cosine


def train(
    args: argparse.Namespace,
    *,
    manifest_validator=None,
    allowed_output_root: Path | None = None,
    checkpoint_metadata: dict[str, Any] | None = None,
) -> Path:
    if args.steps <= 0:
        raise ValueError("--steps must be greater than zero.")
    if args.batch_size <= 0:
        raise ValueError("--batch-size must be greater than zero.")
    if args.sequence_length <= 0:
        raise ValueError("--sequence-length must be greater than zero.")
    if args.learning_rate <= 0:
        raise ValueError("--learning-rate must be greater than zero.")
    if args.eval_interval <= 0 or args.eval_batches <= 0:
        raise ValueError("--eval-interval and --eval-batches must be positive.")
    weight_decay = getattr(args, "weight_decay", 0.01)
    warmup_steps = getattr(args, "warmup_steps", 0)
    cosine_lr = getattr(args, "cosine_lr", False)
    min_lr_ratio = getattr(args, "min_lr_ratio", 0.1)
    if weight_decay < 0:
        raise ValueError("--weight-decay cannot be negative.")
    if warmup_steps < 0:
        raise ValueError("--warmup-steps cannot be negative.")
    if not 0.0 <= min_lr_ratio <= 1.0:
        raise ValueError("--min-lr-ratio must be in [0, 1].")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    reject_evaluation_training_input(args.data, "pretraining corpus")
    if manifest_validator is None:
        reject_experimental_training_input(args.data, "production pretraining corpus")
        validation_data_for_isolation = getattr(args, "validation_data", None)
        if validation_data_for_isolation is not None:
            reject_experimental_training_input(validation_data_for_isolation, "production validation corpus")
        if args.tokenizer is not None:
            reject_experimental_training_input(args.tokenizer, "production tokenizer")
    if allowed_output_root is not None:
        args.output = require_output_under(allowed_output_root, args.output)
    if args.output.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing checkpoint: {args.output}. Choose a new candidate path."
        )
    data_manifest = getattr(args, "data_manifest", None)
    if data_manifest is None:
        raise ValueError("--data-manifest is required for reproducible training.")
    if not data_manifest.is_file():
        raise FileNotFoundError(f"Data source manifest was not found: {data_manifest}")
    if manifest_validator is None:
        validate_english_manifest(data_manifest)
    else:
        manifest_validator(data_manifest, args.data)
    training_data_sha256 = sha256_file(args.data)
    data_manifest_sha256 = sha256_file(data_manifest)
    device = choose_device(args.device)
    tokenizer = tokenizer_from_config(tokenizer_path=args.tokenizer)
    validation_data_path = getattr(args, "validation_data", None)
    if validation_data_path is not None:
        reject_evaluation_training_input(validation_data_path, "validation corpus")
        train_data = load_token_data(args.data, tokenizer)
        validation_data = load_token_data(validation_data_path, tokenizer)
        if train_data.numel() <= args.sequence_length:
            raise ValueError("Training corpus must contain more tokens than sequence_length.")
        if validation_data.numel() <= args.sequence_length:
            raise ValueError("Validation corpus must contain more tokens than sequence_length.")
    else:
        all_tokens = load_token_data(args.data, tokenizer)
        train_data, validation_data = split_data(all_tokens, args.sequence_length)

    config = LoeLMConfig(
        vocab_size=tokenizer.vocab_size,
        max_sequence_length=args.sequence_length,
        embedding_dimension=args.embedding_dimension,
        attention_heads=args.attention_heads,
        transformer_layers=args.layers,
        dropout=args.dropout,
        pad_token_id=tokenizer.pad_token_id,
    )
    model = LoeLM(config)
    prior_steps = 0
    if args.init_checkpoint is not None:
        if not args.init_checkpoint.is_file():
            raise FileNotFoundError(f"Initial checkpoint was not found: {args.init_checkpoint}")
        initial_checkpoint = torch.load(
            args.init_checkpoint, map_location="cpu", weights_only=True
        )
        reject_experimental_checkpoint(initial_checkpoint)
        if initial_checkpoint.get("model_type") != "LoeLM":
            raise ValueError("--init-checkpoint is not a LoeLM checkpoint.")
        try:
            initial_config = LoeLMConfig(**initial_checkpoint["config"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("--init-checkpoint has an invalid model configuration.") from error
        if initial_config != config:
            raise ValueError(
                "--init-checkpoint architecture does not match the requested model. "
                f"Checkpoint: {initial_config}; requested: {config}."
            )
        model.load_state_dict(initial_checkpoint["model_state_dict"])
        prior_tokenizer = initial_checkpoint.get("tokenizer_config", {"type": "byte"})
        if prior_tokenizer != tokenizer.checkpoint_config():
            raise ValueError("--init-checkpoint tokenizer does not match the requested tokenizer.")
        prior_steps = int(initial_checkpoint.get("training_steps", 0))
    model = model.to(device)
    optimizer = build_optimizer(
        model,
        learning_rate=args.learning_rate,
        weight_decay=weight_decay,
    )

    parameter_count = model.count_parameters()
    print(f"Device: {device}")
    print(f"Training tokens: {train_data.numel():,}")
    print(f"Validation tokens: {validation_data.numel():,}")
    print(f"Trainable parameters: {parameter_count:,}")
    print(f"Additional training steps: {args.steps:,}")
    if args.init_checkpoint is not None:
        print(f"Warm-start checkpoint: {args.init_checkpoint} ({prior_steps:,} prior steps)")

    started_at = time.time()
    initial_metrics = estimate_loss(
        model,
        train_data,
        validation_data,
        batch_size=args.batch_size,
        sequence_length=args.sequence_length,
        batches=args.eval_batches,
        device=device,
    )
    best_validation_loss = initial_metrics["validation"]
    best_step = prior_steps
    best_state_dict: dict[str, torch.Tensor] = {
        key: value.detach().cpu().clone()
        for key, value in model.state_dict().items()
    }
    print(
        f"Starting checkpoint | train loss {initial_metrics['train']:.4f} | "
        f"validation loss {initial_metrics['validation']:.4f}"
    )
    total_steps = prior_steps + args.steps
    for step in range(1, args.steps + 1):
        global_step = prior_steps + step
        current_lr = get_scheduled_lr(
            step,
            args.steps,
            args.learning_rate,
            warmup_steps=warmup_steps,
            cosine_lr=cosine_lr,
            min_lr_ratio=min_lr_ratio,
        )
        for group in optimizer.param_groups:
            group["lr"] = current_lr
        model.train()
        inputs, targets = get_batch(
            train_data,
            args.batch_size,
            args.sequence_length,
            device,
        )

        optimizer.zero_grad(set_to_none=True)
        output = model(inputs, targets)
        loss = output["loss"]

        if loss is None or not torch.isfinite(loss):
            raise RuntimeError(f"Invalid training loss at step {step}.")

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        if step % args.eval_interval == 0 or step == args.steps:
            metrics = estimate_loss(
                model,
                train_data,
                validation_data,
                batch_size=args.batch_size,
                sequence_length=args.sequence_length,
                batches=args.eval_batches,
                device=device,
            )
            print(
                f"Step {global_step:>5}/{total_steps} | "
                f"train loss {metrics['train']:.4f} | "
                f"validation loss {metrics['validation']:.4f}"
            )
            # Preserve the best observed validation model, not simply the final
            # step (which may have begun to overfit). Clone to CPU to avoid
            # retaining an additional full GPU copy throughout training.
            if metrics["validation"] < best_validation_loss:
                best_validation_loss = metrics["validation"]
                best_step = global_step
                best_state_dict = {
                    key: value.detach().cpu().clone()
                    for key, value in model.state_dict().items()
                }

    if best_state_dict is None:
        raise RuntimeError("Training completed without a validation checkpoint.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "model_type": "LoeLM",
        "config": {
            "vocab_size": config.vocab_size,
            "max_sequence_length": config.max_sequence_length,
            "embedding_dimension": config.embedding_dimension,
            "attention_heads": config.attention_heads,
            "transformer_layers": config.transformer_layers,
            "dropout": config.dropout,
            "bias": config.bias,
            "pad_token_id": config.pad_token_id,
        },
        "model_state_dict": best_state_dict,
        "tokenizer_config": tokenizer.checkpoint_config(),
        "best_validation_loss": best_validation_loss,
        "best_step": best_step,
        "best_checkpoint_step": best_step,
        "optimizer_state_dict": optimizer.state_dict(),
        "training_steps": total_steps,
        "steps_this_run": args.steps,
        "initial_checkpoint": str(args.init_checkpoint) if args.init_checkpoint else None,
        "initial_checkpoint_sha256": (sha256_file(args.init_checkpoint)
                                       if args.init_checkpoint else None),
        "training_data_path": str(args.data),
        "training_data_sha256": training_data_sha256,
        "data_manifest_path": str(data_manifest) if data_manifest else None,
        "data_manifest_sha256": data_manifest_sha256,
        "code_revision": repository_revision(),
        "learning_rate": args.learning_rate,
        "training_config": {
            "batch_size": args.batch_size,
            "sequence_length": args.sequence_length,
            "embedding_dimension": args.embedding_dimension,
            "attention_heads": args.attention_heads,
            "layers": args.layers,
            "dropout": args.dropout,
            "eval_interval": args.eval_interval,
            "eval_batches": args.eval_batches,
            "seed": args.seed,
            "device": str(device),
        },
        "training_tokens": int(train_data.numel()),
        "validation_tokens": int(validation_data.numel()),
        "seed": args.seed,
    }
    if checkpoint_metadata:
        checkpoint.update(checkpoint_metadata)
    torch.save(checkpoint, args.output)

    elapsed = time.time() - started_at
    print(f"Best checkpoint saved to: {args.output}")
    print(f"Best validation loss: {best_validation_loss:.4f} at step {best_step}")
    print(f"Training finished in {elapsed:.1f} seconds.")
    print("This checkpoint is an early experiment, not a capable general-purpose assistant.")
    return args.output


def main() -> None:
    args = parse_args()
    try:
        train(args)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM training error: {error}") from error


if __name__ == "__main__":
    main()
