"""Supervised fine-tuning (SFT) runner for LoeLM V1.

Reuses loelm.finetune (read_jsonl, encode_instruction) and loelm.v1.train_v1
utilities to provide:
- Assistant-only masked loss including EOS.
- Full LoeLM V1 checkpoint & BPE tokenizer compatibility.
- CUDA/CPU auto-detection, BF16/FP16/FP32 mixed precision, grad accumulation,
  gradient clipping, warmup + cosine LR.
- Atomic checkpoint saving and exact resume (optimizer, scaler, RNG, step).
- Protected legacy checkpoint guards.
"""
from __future__ import annotations

import argparse
from dataclasses import fields
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

import torch

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from data_isolation import reject_evaluation_training_input, reject_experimental_training_input
from finetune import encode_instruction, read_jsonl
from model import LoeLM, LoeLMConfig
from tokenizer import tokenizer_from_config
from v1.checkpoint_io import load_training_checkpoint
from v1.config import LOELM_V1_NAME, assert_not_protected_checkpoint
from v1.train_v1 import (
    atomic_torch_save,
    autocast_context,
    detect_device,
    get_lr,
    resolve_precision,
    set_seed,
)


def _collate_batch(
    encoded: list[tuple[list[int], list[int], list[float]]],
    pad_id: int,
    device: torch.device,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    max_len = max(len(x) for x, _, _ in encoded)
    inputs, targets, masks = [], [], []
    for x, y, m in encoded:
        pad_n = max_len - len(x)
        inputs.append(x + [pad_id] * pad_n)
        targets.append(y + [pad_id] * pad_n)
        masks.append(m + [0.0] * pad_n)
    return (
        torch.tensor(inputs, dtype=torch.long, device=device),
        torch.tensor(targets, dtype=torch.long, device=device),
        torch.tensor(masks, dtype=torch.float32, device=device),
    )


def _save_sft_checkpoint(
    *,
    path: Path,
    model: LoeLM,
    optimizer: torch.optim.AdamW,
    scaler: torch.amp.GradScaler | None,
    tokenizer: Any,
    step: int,
    best_val_loss: float,
    last_train_loss: float,
) -> None:
    payload: dict[str, Any] = {
        "model_type": "LoeLM",
        "model_name": LOELM_V1_NAME,
        "stage": "sft",
        "config": model.config.__dict__.copy(),
        "model_config": model.config.__dict__.copy(),
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scaler_state_dict": scaler.state_dict() if scaler is not None else None,
        "tokenizer_config": tokenizer.checkpoint_config(),
        "step": step,
        "best_val_loss": best_val_loss,
        "last_train_loss": last_train_loss,
        "rng_state_python": random.getstate(),
        "rng_state_torch": torch.get_rng_state(),
        "rng_state_cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
    }
    atomic_torch_save(payload, path)


@torch.no_grad()
def _eval_sft(
    model: LoeLM,
    val_encoded: list[tuple[list[int], list[int], list[float]]],
    pad_id: int,
    batch_size: int,
    device: torch.device,
    precision: str,
) -> float:
    model.eval()
    total_weighted_loss = 0.0
    total_supervised_tokens = 0.0
    for i in range(0, len(val_encoded), batch_size):
        batch = val_encoded[i : i + batch_size]
        x, y, m = _collate_batch(batch, pad_id, device)
        batch_tokens = float(m.sum().item())
        if batch_tokens <= 0.0:
            continue
        with autocast_context(device, precision):
            loss = model(x, y, loss_mask=m)["loss"]
        total_weighted_loss += float(loss.item()) * batch_tokens
        total_supervised_tokens += batch_tokens
    model.train()
    if total_supervised_tokens <= 0.0:
        raise ValueError("SFT validation dataset contains zero supervised non-padding tokens.")
    return total_weighted_loss / total_supervised_tokens


def _validate_resume(ckpt: dict[str, Any], *, device: torch.device, use_scaler: bool, max_steps: int) -> None:
    required = {"model_type", "model_name", "stage", "config", "model_state_dict",
                "tokenizer_config", "optimizer_state_dict", "step", "best_val_loss",
                "last_train_loss", "rng_state_python", "rng_state_torch",
                "rng_state_cuda", "scaler_state_dict"}
    missing = sorted(required - ckpt.keys())
    if missing:
        raise ValueError(f"Incomplete SFT resume; missing fields: {', '.join(missing)}")
    if (ckpt["model_type"], ckpt["model_name"], ckpt["stage"]) != ("LoeLM", LOELM_V1_NAME, "sft"):
        raise ValueError("--resume requires a LoeLM V1 SFT checkpoint; use --base-checkpoint for a fresh start.")
    if type(ckpt["step"]) is not int or not 0 <= ckpt["step"] <= max_steps:
        raise ValueError("Invalid SFT resume step for the requested max_steps.")
    for key in ("best_val_loss", "last_train_loss"):
        if type(ckpt[key]) not in (float, int) or not ckpt[key] >= 0:
            raise ValueError(f"Invalid SFT resume {key}.")
    if not isinstance(ckpt["config"], dict) or any(f.name not in ckpt["config"] for f in fields(LoeLMConfig)):
        raise ValueError("Incomplete SFT model config.")
    tok = ckpt["tokenizer_config"]
    if not isinstance(tok, dict) or tok.get("type") not in ("bpe", "byte"):
        raise ValueError("Invalid SFT resume tokenizer_config.")
    try:
        random.Random().setstate(ckpt["rng_state_python"])
        torch.Generator().set_state(ckpt["rng_state_torch"])
    except (TypeError, ValueError, RuntimeError, IndexError) as exc:
        raise ValueError("Invalid SFT resume Python or Torch RNG state.") from exc
    cuda = ckpt["rng_state_cuda"]
    if device.type == "cuda" or cuda is not None:
        if not (isinstance(cuda, list) and cuda and len(cuda) == torch.cuda.device_count()
                and all(isinstance(t, torch.Tensor) and t.dtype == torch.uint8 and t.ndim == 1 for t in cuda)):
            raise ValueError("Incompatible SFT resume CUDA RNG state or device count.")
        try:
            for index, state in enumerate(cuda):
                torch.Generator(device=f"cuda:{index}").set_state(state)
        except RuntimeError as exc:
            raise ValueError("Invalid SFT resume CUDA RNG state.") from exc
    scaler = ckpt["scaler_state_dict"]
    if (use_scaler and not isinstance(scaler, dict)) or (not use_scaler and scaler is not None):
        raise ValueError("Incompatible SFT resume precision/scaler state.")


def _restore_adamw(optimizer: torch.optim.AdamW, state: dict[str, Any], step: int) -> None:
    # load_state_dict checks group lengths, but permits missing parameter moments.
    try:
        groups = state["param_groups"]
        if len(groups) != 1 or not {"params", "lr", "betas", "eps", "weight_decay", "amsgrad"} <= groups[0].keys():
            raise ValueError("invalid AdamW parameter group")
        ids = groups[0]["params"]
        params = optimizer.param_groups[0]["params"]
        if list(ids) != list(range(len(params))):
            raise ValueError("incompatible AdamW parameter count")
        slots = state["state"]
        if (step or slots) and set(slots) != set(ids):
            raise ValueError("missing AdamW parameter state")
        for idx, param in zip(ids, params):
            if idx in slots:
                moment = slots[idx]
                for key in ("exp_avg", "exp_avg_sq"):
                    if moment[key].shape != param.shape or moment[key].dtype != param.dtype:
                        raise ValueError(f"incompatible AdamW {key}")
                if not isinstance(moment["step"], torch.Tensor) or moment["step"].numel() != 1:
                    raise ValueError("invalid AdamW step")
        optimizer.load_state_dict(state)
    except (KeyError, TypeError, IndexError, ValueError, RuntimeError, AttributeError) as exc:
        raise ValueError(f"Invalid SFT resume optimizer_state_dict: {exc}") from exc


def finetune_v1(
    *,
    base_checkpoint: Path | None = None,
    train_jsonl: Path,
    val_jsonl: Path,
    checkpoint_dir: Path,
    resume_path: Path | None = None,
    expected_resume_sha256: str | None = None,
    expected_base_sha256: str | None = None,
    device_name: str = "auto",
    precision_req: str = "auto",
    micro_batch_size: int = 4,
    grad_accum: int = 4,
    max_steps: int = 2000,
    learning_rate: float = 5e-5,
    min_lr_ratio: float = 0.1,
    weight_decay: float = 0.01,
    warmup_steps: int = 50,
    grad_clip: float = 1.0,
    eval_interval: int = 100,
    save_interval: int = 200,
    log_interval: int = 10,
    seed: int = 1337,
) -> dict[str, Any]:
    if expected_resume_sha256 is not None and resume_path is None:
        raise ValueError("--expected-resume-sha256 requires --resume.")
    if resume_path is not None and expected_base_sha256 is not None:
        raise ValueError("--expected-base-sha256 cannot be used with --resume.")
    reject_evaluation_training_input(train_jsonl, "LoeLM V1 SFT train data")
    reject_experimental_training_input(train_jsonl, "LoeLM V1 SFT train data")
    reject_evaluation_training_input(val_jsonl, "LoeLM V1 SFT val data")
    assert_not_protected_checkpoint(checkpoint_dir / "latest_sft.pt")
    assert_not_protected_checkpoint(checkpoint_dir / "best_sft.pt")

    device = detect_device(device_name)
    precision = resolve_precision(precision_req, device)
    set_seed(seed)

    load_path = resume_path if resume_path is not None else base_checkpoint
    if load_path is None:
        raise ValueError("Specify --base-checkpoint for a fresh start or --resume to continue SFT.")
    if not load_path.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {load_path}")

    ckpt = load_training_checkpoint(load_path, expected_resume_sha256 if resume_path else expected_base_sha256)
    use_scaler = device.type == "cuda" and precision == "fp16"
    if resume_path is not None:
        _validate_resume(ckpt, device=device, use_scaler=use_scaler, max_steps=max_steps)
    if ckpt.get("model_type") != "LoeLM":
        raise ValueError("The checkpoint is not a LoeLM checkpoint")
    try:
        tokenizer = tokenizer_from_config(ckpt.get("tokenizer_config"))
    except Exception as exc:
        raise ValueError("Invalid checkpoint tokenizer_config.") from exc
    model_config = LoeLMConfig(**ckpt["config"])
    if tokenizer.vocab_size != model_config.vocab_size:
        raise ValueError("Checkpoint tokenizer and model vocabulary sizes do not match.")
    model = LoeLM(model_config)
    try:
        model.load_state_dict(ckpt["model_state_dict"])
    except (KeyError, RuntimeError, TypeError) as exc:
        raise ValueError(f"Incompatible checkpoint model_state_dict: {exc}") from exc
    model = model.to(device)
    seq_len = model.config.max_sequence_length

    train_rows = read_jsonl(train_jsonl)
    val_rows = read_jsonl(val_jsonl)
    train_encoded = [encode_instruction(r["prompt"], r["response"], tokenizer, seq_len) for r in train_rows]
    val_encoded = [encode_instruction(r["prompt"], r["response"], tokenizer, seq_len) for r in val_rows]

    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    scaler = torch.amp.GradScaler("cuda", enabled=use_scaler) if use_scaler else None

    start_step = 0
    best_val_loss = float("inf")
    last_loss = 0.0
    if resume_path is not None:
        start_step = ckpt["step"]
        best_val_loss = ckpt["best_val_loss"]
        last_loss = ckpt["last_train_loss"]
        _restore_adamw(optimizer, ckpt["optimizer_state_dict"], start_step)
        if scaler is not None:
            try:
                scaler.load_state_dict(ckpt["scaler_state_dict"])
            except (KeyError, TypeError, ValueError, RuntimeError) as exc:
                raise ValueError("Invalid SFT resume scaler_state_dict.") from exc
        random.setstate(ckpt["rng_state_python"])
        torch.set_rng_state(ckpt["rng_state_torch"])
        if ckpt["rng_state_cuda"] is not None:
            torch.cuda.set_rng_state_all(ckpt["rng_state_cuda"])

    del ckpt

    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    latest_path = checkpoint_dir / "latest_sft.pt"
    best_path = checkpoint_dir / "best_sft.pt"
    metrics_path = checkpoint_dir / "sft_metrics.jsonl"

    model.train()
    t0 = time.perf_counter()

    for step in range(start_step, max_steps):
        lr = get_lr(step, max_steps, learning_rate, warmup_steps, min_lr_ratio)
        for group in optimizer.param_groups:
            group["lr"] = lr

        optimizer.zero_grad(set_to_none=True)
        step_loss = 0.0
        for _ in range(grad_accum):
            batch = [random.choice(train_encoded) for _ in range(micro_batch_size)]
            x, y, m = _collate_batch(batch, tokenizer.pad_token_id, device)
            with autocast_context(device, precision):
                loss = model(x, y, loss_mask=m)["loss"]
                scaled = loss / grad_accum
            if scaler is not None:
                scaler.scale(scaled).backward()
            else:
                scaled.backward()
            step_loss += float(loss.item()) / grad_accum

        if scaler is not None:
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
            scaler.step(optimizer)
            scaler.update()
        else:
            torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
            optimizer.step()

        last_loss = step_loss
        completed = step + 1

        if completed % log_interval == 0 or completed == max_steps:
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps({
                    "step": completed,
                    "train_loss": round(step_loss, 6),
                    "lr": lr,
                    "elapsed_s": round(time.perf_counter() - t0, 2),
                }) + "\n")

        if completed % eval_interval == 0 or completed == max_steps:
            val_loss = _eval_sft(model, val_encoded, tokenizer.pad_token_id, micro_batch_size, device, precision)
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps({
                    "step": completed,
                    "val_loss": round(val_loss, 6),
                    "train_loss": round(step_loss, 6),
                    "lr": lr,
                    "elapsed_s": round(time.perf_counter() - t0, 2),
                }) + "\n")
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                _save_sft_checkpoint(
                    path=best_path, model=model, optimizer=optimizer, scaler=scaler,
                    tokenizer=tokenizer, step=completed, best_val_loss=best_val_loss,
                    last_train_loss=last_loss,
                )

        if completed % save_interval == 0 or completed == max_steps:
            _save_sft_checkpoint(
                path=latest_path, model=model, optimizer=optimizer, scaler=scaler,
                tokenizer=tokenizer, step=completed, best_val_loss=best_val_loss,
                last_train_loss=last_loss,
            )

    return {
        "model_name": LOELM_V1_NAME,
        "stage": "sft",
        "device": str(device),
        "precision": precision,
        "start_step": start_step,
        "final_step": max_steps,
        "last_train_loss": last_loss,
        "best_val_loss": best_val_loss,
        "latest_checkpoint": str(latest_path),
        "best_checkpoint": str(best_path),
        "metrics_log": str(metrics_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-checkpoint", type=Path)
    parser.add_argument("--expected-base-sha256", help="Trusted digest for the initial SFT base checkpoint.")
    parser.add_argument("--train-jsonl", type=Path, required=True)
    parser.add_argument("--val-jsonl", type=Path, required=True)
    parser.add_argument("--checkpoint-dir", type=Path, default=Path("loelm/artifacts/v1/sft_checkpoints"))
    parser.add_argument("--resume", type=Path, default=None)
    parser.add_argument("--expected-resume-sha256", type=str, default=None,
                        help="Expected SHA-256 for --resume (required on Colab Drive).")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--precision", choices=("auto", "bf16", "fp16", "fp32"), default="auto")
    parser.add_argument("--micro-batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=2000)
    parser.add_argument("--learning-rate", type=float, default=5e-5)
    parser.add_argument("--min-lr-ratio", type=float, default=0.1)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--warmup-steps", type=int, default=50)
    parser.add_argument("--grad-clip", type=float, default=1.0)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--save-interval", type=int, default=200)
    parser.add_argument("--log-interval", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1337)
    args = parser.parse_args()
    print(json.dumps(finetune_v1(
        base_checkpoint=args.base_checkpoint,
        expected_base_sha256=args.expected_base_sha256,
        train_jsonl=args.train_jsonl,
        val_jsonl=args.val_jsonl,
        checkpoint_dir=args.checkpoint_dir,
        resume_path=args.resume,
        expected_resume_sha256=args.expected_resume_sha256,
        device_name=args.device,
        precision_req=args.precision,
        micro_batch_size=args.micro_batch_size,
        grad_accum=args.grad_accum,
        max_steps=args.max_steps,
        learning_rate=args.learning_rate,
        min_lr_ratio=args.min_lr_ratio,
        weight_decay=args.weight_decay,
        warmup_steps=args.warmup_steps,
        grad_clip=args.grad_clip,
        eval_interval=args.eval_interval,
        save_interval=args.save_interval,
        log_interval=args.log_interval,
        seed=args.seed,
    ), indent=2))


if __name__ == "__main__":
    main()
