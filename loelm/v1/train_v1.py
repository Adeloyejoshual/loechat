"""GPU-ready pretraining pipeline for LoeLM V1 (Google Colab / CUDA / CPU).

Features:
- Automatic GPU detection (CUDA / CPU).
- Mixed precision training (bf16 / fp16 with GradScaler / fp32).
- Gradient accumulation for large effective batch sizes on limited VRAM.
- Gradient clipping.
- Linear warmup + cosine learning-rate decay.
- Atomic checkpoint saving (model + optimizer + scaler + step + best_val_loss
  + RNG states + tokenizer config) to local or Google Drive directories.
- Exact checkpoint resume (--resume) for recovery after Colab disconnects.
- JSONL training & validation loss history tracking.
- Protects legacy checkpoints (loelm-en-v2.pt, loelm-en-first.pt).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

import torch

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from bpe_tokenizer import LoeLMBPETokenizer
from data_isolation import reject_evaluation_training_input, reject_experimental_training_input
from model import LoeLM, LoeLMConfig
from v1.config import (
    LOELM_V1_NAME,
    LOELM_V1_TRAINING_DEFAULTS,
    LoeLMV1Config,
    assert_not_protected_checkpoint,
)


def detect_device(requested: str = "auto") -> torch.device:
    if requested == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested, but no CUDA GPU is available.")
    return torch.device(requested)


def resolve_precision(requested: str, device: torch.device) -> str:
    if device.type != "cuda":
        return "fp32"
    if requested == "auto":
        return "bf16" if torch.cuda.is_bf16_supported() else "fp16"
    if requested in ("bf16", "fp16", "fp32"):
        return requested
    raise ValueError(f"Unsupported precision mode: {requested}")


def autocast_context(device: torch.device, precision: str):
    if device.type == "cuda" and precision == "bf16":
        return torch.amp.autocast("cuda", dtype=torch.bfloat16)
    if device.type == "cuda" and precision == "fp16":
        return torch.amp.autocast("cuda", dtype=torch.float16)
    return contextlib.nullcontext()


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def get_lr(step: int, max_steps: int, base_lr: float, warmup_steps: int, min_lr_ratio: float) -> float:
    min_lr = base_lr * min_lr_ratio
    if warmup_steps > 0 and step < warmup_steps:
        return base_lr * (step + 1) / warmup_steps
    if max_steps <= warmup_steps:
        return base_lr
    progress = (step - warmup_steps) / max(1, max_steps - warmup_steps)
    progress = min(max(progress, 0.0), 1.0)
    cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
    return min_lr + (base_lr - min_lr) * cosine


def sample_batch(
    tokens: torch.Tensor,
    batch_size: int,
    seq_len: int,
    device: torch.device,
) -> tuple[torch.Tensor, torch.Tensor]:
    max_start = tokens.numel() - seq_len - 1
    if max_start <= 0:
        raise ValueError(
            f"Token stream ({tokens.numel()} tokens) is too short for sequence_length={seq_len}."
        )
    starts = torch.randint(0, max_start, (batch_size,))
    x = torch.stack([tokens[s : s + seq_len] for s in starts])
    y = torch.stack([tokens[s + 1 : s + 1 + seq_len] for s in starts])
    if device.type == "cuda":
        x = x.pin_memory().to(device, non_blocking=True)
        y = y.pin_memory().to(device, non_blocking=True)
    else:
        x = x.to(device)
        y = y.to(device)
    return x, y


@torch.no_grad()
def evaluate(
    model: LoeLM,
    val_tokens: torch.Tensor,
    batch_size: int,
    seq_len: int,
    eval_batches: int,
    device: torch.device,
    precision: str,
) -> float:
    model.eval()
    losses: list[float] = []
    for _ in range(eval_batches):
        x, y = sample_batch(val_tokens, batch_size, seq_len, device)
        with autocast_context(device, precision):
            loss = model(x, y)["loss"]
        losses.append(float(loss.item()))
    model.train()
    return sum(losses) / max(1, len(losses))


def atomic_torch_save(payload: dict[str, Any], target: Path) -> None:
    """Write checkpoint atomically so a Colab disconnect never leaves a corrupt file."""
    assert_not_protected_checkpoint(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(target.suffix + ".tmp")
    torch.save(payload, tmp_path)
    os.replace(tmp_path, target)


def build_optimizer(model: LoeLM, cfg: LoeLMV1Config) -> torch.optim.AdamW:
    decay, no_decay = [], []
    for name, param in model.named_parameters():
        if not param.requires_grad:
            continue
        if param.dim() < 2 or "bias" in name or "norm" in name:
            no_decay.append(param)
        else:
            decay.append(param)
    return torch.optim.AdamW(
        [
            {"params": decay, "weight_decay": cfg.weight_decay},
            {"params": no_decay, "weight_decay": 0.0},
        ],
        lr=cfg.learning_rate,
        betas=(cfg.beta1, cfg.beta2),
    )


def save_checkpoint(
    *,
    path: Path,
    model: LoeLM,
    optimizer: torch.optim.AdamW,
    scaler: torch.amp.GradScaler | None,
    tokenizer: LoeLMBPETokenizer,
    step: int,
    best_val_loss: float,
    train_loss: float,
    cfg: LoeLMV1Config,
) -> None:
    payload: dict[str, Any] = {
        "model_type": "LoeLM",
        "model_name": LOELM_V1_NAME,
        "config": model.config.__dict__.copy(),
        "model_config": model.config.__dict__.copy(),
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scaler_state_dict": scaler.state_dict() if scaler is not None else None,
        "tokenizer_config": tokenizer.checkpoint_config(),
        "step": step,
        "best_val_loss": best_val_loss,
        "last_train_loss": train_loss,
        "v1_training_config": cfg.to_dict(),
        "rng_state_python": random.getstate(),
        "rng_state_torch": torch.get_rng_state(),
        "rng_state_cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
    }
    atomic_torch_save(payload, path)


def train(
    *,
    train_text: Path,
    val_text: Path,
    tokenizer_path: Path,
    checkpoint_dir: Path,
    cfg: LoeLMV1Config,
    device_name: str = "auto",
    resume_path: Path | None = None,
    expected_resume_sha256: str | None = None,
) -> dict[str, Any]:
    reject_evaluation_training_input(train_text, "LoeLM V1 pretraining corpus")
    reject_experimental_training_input(train_text, "LoeLM V1 pretraining corpus")
    reject_evaluation_training_input(val_text, "LoeLM V1 validation corpus")
    assert_not_protected_checkpoint(checkpoint_dir / "latest.pt")
    assert_not_protected_checkpoint(checkpoint_dir / "best.pt")

    device = detect_device(device_name)
    precision = resolve_precision(cfg.precision, device)
    set_seed(cfg.seed)

    tokenizer = LoeLMBPETokenizer.from_file(tokenizer_path)
    model_cfg = cfg.to_model_config()
    if tokenizer.vocab_size != model_cfg.vocab_size:
        raise ValueError(
            f"Tokenizer vocab_size ({tokenizer.vocab_size}) != model vocab_size ({model_cfg.vocab_size})."
        )

    if cfg.micro_batch_size < 1:
        raise ValueError(f"micro_batch_size must be >= 1, got {cfg.micro_batch_size}.")
    if cfg.gradient_accumulation_steps < 1:
        raise ValueError(
            f"gradient_accumulation_steps must be >= 1, got {cfg.gradient_accumulation_steps}."
        )
    if cfg.max_steps < 1:
        raise ValueError(f"max_steps must be >= 1, got {cfg.max_steps}.")

    train_raw = train_text.read_text(encoding="utf-8")
    if not train_raw.strip():
        raise ValueError(f"Training data is empty: {train_text}")
    val_raw = val_text.read_text(encoding="utf-8")
    if not val_raw.strip():
        raise ValueError(f"Validation data is empty: {val_text}")

    train_tokens = torch.tensor(
        tokenizer.encode_training_text(train_raw),
        dtype=torch.long,
    )
    val_tokens = torch.tensor(
        tokenizer.encode_training_text(val_raw),
        dtype=torch.long,
    )

    for split_label, tok_tensor in (("training", train_tokens), ("validation", val_tokens)):
        if tok_tensor.numel() <= model_cfg.max_sequence_length + 1:
            raise ValueError(
                f"{split_label.capitalize()} dataset ({tok_tensor.numel()} tokens) is too small "
                f"for sequence_length={model_cfg.max_sequence_length}."
            )
        if int(tok_tensor.min().item()) < 0 or int(tok_tensor.max().item()) >= model_cfg.vocab_size:
            raise ValueError(
                f"{split_label.capitalize()} dataset contains token IDs outside [0, {model_cfg.vocab_size})."
            )

    model = LoeLM(model_cfg).to(device)
    optimizer = build_optimizer(model, cfg)
    use_scaler = device.type == "cuda" and precision == "fp16"
    scaler = torch.amp.GradScaler("cuda", enabled=use_scaler) if use_scaler else None

    start_step = 0
    best_val_loss = float("inf")
    if resume_path is not None:
        if not resume_path.is_file():
            raise FileNotFoundError(f"Resume checkpoint not found: {resume_path}")
        if expected_resume_sha256 is not None:
            norm_expected = expected_resume_sha256.strip().lower()
            if not re.fullmatch(r"[a-f0-9]{64}", norm_expected):
                raise ValueError("expected_resume_sha256 must be a 64-character lowercase hex SHA-256 digest.")
            actual_sha = hashlib.sha256(resume_path.read_bytes()).hexdigest()
            if not secrets.compare_digest(actual_sha, norm_expected):
                raise RuntimeError(
                    f"Resume checkpoint SHA-256 mismatch: expected {norm_expected}, got {actual_sha}."
                )
        ckpt = torch.load(resume_path, map_location="cpu", weights_only=False)
        if not isinstance(ckpt, dict):
            raise ValueError(f"Resume checkpoint is not a valid dict: {resume_path}")
        for required_key in ("model_state_dict", "optimizer_state_dict", "step", "best_val_loss"):
            if required_key not in ckpt:
                raise ValueError(f"Resume checkpoint is missing required field: {required_key}")
        saved_cfg = ckpt.get("config") or ckpt.get("model_config")
        if not isinstance(saved_cfg, dict):
            raise ValueError("Resume checkpoint is missing model configuration.")
        for field in (
            "vocab_size",
            "max_sequence_length",
            "embedding_dimension",
            "attention_heads",
            "transformer_layers",
        ):
            if saved_cfg.get(field) != getattr(model_cfg, field):
                raise ValueError(
                    f"Checkpoint architecture mismatch on '{field}': "
                    f"checkpoint={saved_cfg.get(field)} vs current={getattr(model_cfg, field)}."
                )
        saved_tok_cfg = ckpt.get("tokenizer_config")
        if isinstance(saved_tok_cfg, dict) and saved_tok_cfg.get("type") == "bpe":
            try:
                saved_tok = LoeLMBPETokenizer.from_json(saved_tok_cfg["serialized"])
            except Exception as exc:
                raise ValueError("Resume checkpoint contains an unreadable tokenizer config.") from exc
            if saved_tok.vocab_size != tokenizer.vocab_size or saved_tok.to_json() != tokenizer.to_json():
                raise ValueError("Resume checkpoint tokenizer does not match the provided --tokenizer.")
        model.load_state_dict(ckpt["model_state_dict"])
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
        if scaler is not None and ckpt.get("scaler_state_dict") is not None:
            scaler.load_state_dict(ckpt["scaler_state_dict"])
        start_step = int(ckpt["step"])
        best_val_loss = float(ckpt["best_val_loss"])
        if ckpt.get("rng_state_python") is not None:
            random.setstate(ckpt["rng_state_python"])
        if ckpt.get("rng_state_torch") is not None:
            torch.set_rng_state(ckpt["rng_state_torch"])
        if torch.cuda.is_available() and ckpt.get("rng_state_cuda") is not None:
            torch.cuda.set_rng_state_all(ckpt["rng_state_cuda"])

    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = checkpoint_dir / "metrics.jsonl"
    latest_path = checkpoint_dir / "latest.pt"
    best_path = checkpoint_dir / "best.pt"

    param_count = sum(p.numel() for p in model.parameters())
    model.train()
    last_train_loss = 0.0
    t0 = time.perf_counter()

    for step in range(start_step, cfg.max_steps):
        lr = get_lr(step, cfg.max_steps, cfg.learning_rate, cfg.warmup_steps, cfg.min_lr_ratio)
        for group in optimizer.param_groups:
            group["lr"] = lr

        optimizer.zero_grad(set_to_none=True)
        step_loss = 0.0
        for _ in range(cfg.gradient_accumulation_steps):
            x, y = sample_batch(train_tokens, cfg.micro_batch_size, model_cfg.max_sequence_length, device)
            with autocast_context(device, precision):
                loss = model(x, y)["loss"]
                scaled_loss = loss / cfg.gradient_accumulation_steps
            if scaler is not None:
                scaler.scale(scaled_loss).backward()
            else:
                scaled_loss.backward()
            step_loss += float(loss.item()) / cfg.gradient_accumulation_steps

        if scaler is not None:
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.grad_clip_norm)
            scaler.step(optimizer)
            scaler.update()
        else:
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.grad_clip_norm)
            optimizer.step()

        last_train_loss = step_loss
        completed_step = step + 1

        if completed_step % cfg.log_interval == 0 or completed_step == cfg.max_steps:
            record = {
                "step": completed_step,
                "train_loss": round(step_loss, 6),
                "lr": lr,
                "elapsed_s": round(time.perf_counter() - t0, 2),
            }
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps(record) + "\n")

        if completed_step % cfg.eval_interval == 0 or completed_step == cfg.max_steps:
            val_loss = evaluate(
                model,
                val_tokens,
                cfg.micro_batch_size,
                model_cfg.max_sequence_length,
                cfg.eval_batches,
                device,
                precision,
            )
            record = {
                "step": completed_step,
                "val_loss": round(val_loss, 6),
                "train_loss": round(step_loss, 6),
                "lr": lr,
                "elapsed_s": round(time.perf_counter() - t0, 2),
            }
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps(record) + "\n")
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                save_checkpoint(
                    path=best_path,
                    model=model,
                    optimizer=optimizer,
                    scaler=scaler,
                    tokenizer=tokenizer,
                    step=completed_step,
                    best_val_loss=best_val_loss,
                    train_loss=last_train_loss,
                    cfg=cfg,
                )

        if completed_step % cfg.save_interval == 0 or completed_step == cfg.max_steps:
            save_checkpoint(
                path=latest_path,
                model=model,
                optimizer=optimizer,
                scaler=scaler,
                tokenizer=tokenizer,
                step=completed_step,
                best_val_loss=best_val_loss,
                train_loss=last_train_loss,
                cfg=cfg,
            )

    return {
        "model_name": LOELM_V1_NAME,
        "parameters": param_count,
        "device": str(device),
        "precision": precision,
        "start_step": start_step,
        "final_step": cfg.max_steps,
        "last_train_loss": last_train_loss,
        "best_val_loss": best_val_loss,
        "latest_checkpoint": str(latest_path),
        "best_checkpoint": str(best_path),
        "metrics_log": str(metrics_path),
    }


def parse_args() -> argparse.Namespace:
    d = LOELM_V1_TRAINING_DEFAULTS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-text", type=Path, required=True)
    parser.add_argument("--val-text", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--checkpoint-dir", type=Path, default=Path("loelm/artifacts/v1/checkpoints"))
    parser.add_argument("--resume", type=Path, default=None,
                        help="Resume exact state from a saved latest.pt checkpoint.")
    parser.add_argument("--expected-resume-sha256", type=str, default=None,
                        help="Optional expected SHA-256 hex digest to verify --resume before torch.load.")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--precision", choices=("auto", "bf16", "fp16", "fp32"), default=d.precision)
    parser.add_argument("--vocab-size", type=int, default=d.vocab_size)
    parser.add_argument("--sequence-length", type=int, default=d.max_sequence_length)
    parser.add_argument("--embedding-dimension", type=int, default=d.embedding_dimension)
    parser.add_argument("--attention-heads", type=int, default=d.attention_heads)
    parser.add_argument("--layers", type=int, default=d.transformer_layers)
    parser.add_argument("--dropout", type=float, default=d.dropout)
    parser.add_argument("--micro-batch-size", type=int, default=d.micro_batch_size)
    parser.add_argument("--grad-accum", type=int, default=d.gradient_accumulation_steps)
    parser.add_argument("--max-steps", type=int, default=d.max_steps)
    parser.add_argument("--learning-rate", type=float, default=d.learning_rate)
    parser.add_argument("--min-lr-ratio", type=float, default=d.min_lr_ratio)
    parser.add_argument("--weight-decay", type=float, default=d.weight_decay)
    parser.add_argument("--warmup-steps", type=int, default=d.warmup_steps)
    parser.add_argument("--grad-clip", type=float, default=d.grad_clip_norm)
    parser.add_argument("--eval-interval", type=int, default=d.eval_interval)
    parser.add_argument("--eval-batches", type=int, default=d.eval_batches)
    parser.add_argument("--save-interval", type=int, default=d.save_interval)
    parser.add_argument("--log-interval", type=int, default=d.log_interval)
    parser.add_argument("--seed", type=int, default=d.seed)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = LoeLMV1Config(
        vocab_size=args.vocab_size,
        max_sequence_length=args.sequence_length,
        embedding_dimension=args.embedding_dimension,
        attention_heads=args.attention_heads,
        transformer_layers=args.layers,
        dropout=args.dropout,
        micro_batch_size=args.micro_batch_size,
        gradient_accumulation_steps=args.grad_accum,
        max_steps=args.max_steps,
        learning_rate=args.learning_rate,
        min_lr_ratio=args.min_lr_ratio,
        weight_decay=args.weight_decay,
        warmup_steps=args.warmup_steps,
        grad_clip_norm=args.grad_clip,
        precision=args.precision,
        eval_interval=args.eval_interval,
        eval_batches=args.eval_batches,
        save_interval=args.save_interval,
        log_interval=args.log_interval,
        seed=args.seed,
    )
    summary = train(
        train_text=args.train_text,
        val_text=args.val_text,
        tokenizer_path=args.tokenizer,
        checkpoint_dir=args.checkpoint_dir,
        cfg=cfg,
        device_name=args.device,
        resume_path=args.resume,
        expected_resume_sha256=args.expected_resume_sha256,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
