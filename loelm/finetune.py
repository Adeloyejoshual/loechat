"""Supervised fine-tuning with loss applied only to assistant response tokens."""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path
from typing import Any

import torch
from torch import nn

try:
    from .checkpoint_guard import reject_experimental_checkpoint, require_output_under
    from .data_isolation import EXPERIMENTAL_RUN_ROOT, reject_evaluation_training_input, reject_experimental_training_input
    from .model import LoeLM
    from .conversation_format import format_assistant_prompt
    from .run_metadata import repository_revision, sha256_file
    from .tokenizer import tokenizer_from_config
    from .train import build_optimizer, get_scheduled_lr
    from .validate_english_manifest import validate_english_manifest
except ImportError:
    from checkpoint_guard import reject_experimental_checkpoint, require_output_under
    from data_isolation import EXPERIMENTAL_RUN_ROOT, reject_evaluation_training_input, reject_experimental_training_input
    from model import LoeLM
    from conversation_format import format_assistant_prompt
    from run_metadata import repository_revision, sha256_file
    from tokenizer import tokenizer_from_config
    from train import build_optimizer, get_scheduled_lr
    from validate_english_manifest import validate_english_manifest


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Instruction dataset not found: {path}")
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON in {path} at line {line_number}.") from error
        if not isinstance(row, dict) or not isinstance(row.get("prompt"), str) or not isinstance(row.get("response"), str):
            raise ValueError(f"Each example in {path} needs string prompt and response fields.")
        if not row["prompt"].strip() or not row["response"].strip():
            raise ValueError(f"Empty prompt or response in {path} at line {line_number}.")
        rows.append(row)
    if not rows:
        raise ValueError(f"Instruction dataset is empty: {path}")
    return rows


def encode_instruction(prompt: str, response: str, tokenizer: Any,
                       sequence_length: int) -> tuple[list[int], list[int], list[float]]:
    """Encode User/Assistant boundaries; score only assistant bytes/tokens and EOS."""
    if sequence_length < 8:
        raise ValueError("Instruction tuning sequence_length must be at least 8.")
    if not isinstance(response, str) or not response.strip():
        raise ValueError("Instruction response must be a non-empty string.")
    prefix_text = format_assistant_prompt(prompt)
    prefix_ids = tokenizer.encode(prefix_text)
    answer_ids = tokenizer.encode(response.strip())
    if not answer_ids:
        raise ValueError("Instruction response encodes to no tokens.")
    if len(answer_ids) > sequence_length - 3:
        raise ValueError(
            "Assistant response exceeds the configured sequence budget; increase context "
            "or use a more efficient tokenizer instead of silently truncating the answer."
        )

    # Preserve full assistant supervision and EOS. If context must be trimmed,
    # retain the most recent prompt suffix, including the Assistant: cue.
    max_prefix = sequence_length - 1 - len(answer_ids)
    prefix_ids = prefix_ids[-max_prefix:]
    sequence = [tokenizer.bos_token_id, *prefix_ids, *answer_ids, tokenizer.eos_token_id]
    inputs = sequence[:-1]
    targets = sequence[1:]
    first_answer_target = len(prefix_ids)
    loss_mask = [0.0] * first_answer_target + [1.0] * (len(answer_ids) + 1)
    if not inputs or len(inputs) > sequence_length or len(inputs) != len(loss_mask):
        raise RuntimeError("Internal instruction encoding length invariant failed.")
    if targets[-1] != tokenizer.eos_token_id or loss_mask[-1] != 1.0:
        raise RuntimeError("Assistant EOS target must be supervised.")
    return inputs, targets, loss_mask


def pretokenize_rows(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    sequence_length: int,
) -> list[dict[str, Any]]:
    """Cache encoded instruction tensors once so training loops avoid re-tokenizing."""
    cached: list[dict[str, Any]] = []
    for row in rows:
        x, y, mask = encode_instruction(row["prompt"], row["response"], tokenizer, sequence_length)
        entry = dict(row)
        entry["_encoded"] = (x, y, mask)
        cached.append(entry)
    return cached


def parse_operation_weights(spec: str | None) -> dict[str, float] | None:
    if not spec:
        return None
    weights: dict[str, float] = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"Invalid --operation-weights entry '{part}'; expected op:weight.")
        op, raw_w = part.split(":", 1)
        op = op.strip()
        value = float(raw_w.strip())
        if not op or value <= 0:
            raise ValueError(f"Operation weights must have non-empty op and positive weight: '{part}'.")
        weights[op] = value
    if not weights:
        raise ValueError("--operation-weights cannot be empty.")
    return weights


def _sample_operations(
    other_rows: list[dict[str, Any]],
    count: int,
    rng: random.Random,
    *,
    balance_operations: bool = False,
    operation_weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    if not balance_operations and not operation_weights:
        return [other_rows[rng.randrange(len(other_rows))] for _ in range(count)]
    op_groups: dict[str, list[dict[str, Any]]] = {}
    for row in other_rows:
        if row.get("operation"):
            op_groups.setdefault(str(row["operation"]), []).append(row)
    if len(op_groups) < 2:
        return [other_rows[rng.randrange(len(other_rows))] for _ in range(count)]
    ops = sorted(op_groups.keys())
    if operation_weights:
        weights = [operation_weights.get(op, 1.0) for op in ops]
        chosen_ops = rng.choices(ops, weights=weights, k=count)
        return [
            op_groups[op][rng.randrange(len(op_groups[op]))]
            for op in chosen_ops
        ]
    return [
        op_groups[ops[i % len(ops)]][rng.randrange(len(op_groups[ops[i % len(ops)]]))]
        for i in range(count)
    ]


def sample_training_batch(
    rows: list[dict[str, Any]],
    batch_size: int,
    rng: random.Random,
    conversation_fraction: float = 0.125,
    *,
    balance_operations: bool = False,
    operation_weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Balance conversation vs arithmetic (and optionally arithmetic operations)."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(row.get("task", "other"), []).append(row)
    if len(groups) < 2 or "conversation" not in groups:
        return _sample_operations(
            rows, batch_size, rng,
            balance_operations=balance_operations,
            operation_weights=operation_weights,
        )
    if not 0.0 <= conversation_fraction < 1.0:
        raise ValueError("conversation_fraction must be in [0, 1).")

    if batch_size == 1:
        use_conv = rng.random() < conversation_fraction
        if use_conv:
            pool = groups["conversation"]
            return [pool[rng.randrange(len(pool))]]
        other_rows = [
            row for task, task_rows in groups.items() if task != "conversation"
            for row in task_rows
        ]
        return _sample_operations(
            other_rows, 1, rng,
            balance_operations=balance_operations,
            operation_weights=operation_weights,
        )

    conversation_count = (
        0 if conversation_fraction == 0 else
        min(batch_size - 1, max(1, round(batch_size * conversation_fraction)))
    )
    batch = [
        groups["conversation"][rng.randrange(len(groups["conversation"]))]
        for _ in range(conversation_count)
    ]
    other_rows = [
        row for task, task_rows in groups.items() if task != "conversation"
        for row in task_rows
    ]
    other_count = batch_size - conversation_count
    batch.extend(_sample_operations(
        other_rows, other_count, rng,
        balance_operations=balance_operations,
        operation_weights=operation_weights,
    ))
    rng.shuffle(batch)
    return batch


def collate_examples(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    sequence_length: int,
    device: torch.device,
    *,
    dynamic_padding: bool = False,
    equal_example_weight: bool = False,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    encoded = [
        row["_encoded"]
        if "_encoded" in row
        else encode_instruction(row["prompt"], row["response"], tokenizer, sequence_length)
        for row in rows
    ]
    if dynamic_padding:
        max_len = max(len(x) for x, _, _ in encoded)
        padded_len = min(sequence_length, max(8, ((max_len + 7) // 8) * 8))
    else:
        padded_len = sequence_length

    batch_size = len(rows)
    inputs = torch.full((batch_size, padded_len), tokenizer.pad_token_id, dtype=torch.long)
    targets = torch.full_like(inputs, tokenizer.pad_token_id)
    loss_mask = torch.zeros((batch_size, padded_len), dtype=torch.float32)
    for index, (x, y, mask) in enumerate(encoded):
        length = len(x)
        inputs[index, :length] = torch.tensor(x, dtype=torch.long)
        targets[index, :length] = torch.tensor(y, dtype=torch.long)
        if equal_example_weight:
            answer_tokens = sum(mask)
            scale = (1.0 / answer_tokens) if answer_tokens > 0 else 1.0
            loss_mask[index, :length] = torch.tensor(
                [w * scale for w in mask], dtype=torch.float32
            )
        else:
            loss_mask[index, :length] = torch.tensor(mask, dtype=torch.float32)
    return inputs.to(device), targets.to(device), loss_mask.to(device)


def set_model_dropout(model: LoeLM, dropout: float) -> None:
    if not 0.0 <= dropout < 1.0:
        raise ValueError("dropout must be in the range [0, 1)")
    model.config.dropout = dropout
    for module in model.modules():
        if isinstance(module, nn.Dropout):
            module.p = dropout
        elif isinstance(module, nn.MultiheadAttention):
            module.dropout = dropout


@torch.no_grad()
def _eval_subset_loss(
    model: LoeLM,
    rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    batch_size: int,
    sequence_length: int,
    batches: int,
    device: torch.device,
    seed: int = 2027,
    equal_example_weight: bool = False,
) -> float:
    rng = random.Random(seed)
    losses = []
    if len(rows) <= batch_size * batches:
        # Evaluate every row deterministically when the subset is small (e.g., conversation val).
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            inputs, targets, mask = collate_examples(
                batch, tokenizer, sequence_length, device,
                dynamic_padding=True, equal_example_weight=equal_example_weight,
            )
            loss = model(inputs, targets, loss_mask=mask)["loss"]
            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Non-finite instruction validation loss encountered.")
            losses.append(float(loss.item()))
    else:
        for _ in range(batches):
            batch = [rows[rng.randrange(len(rows))] for _ in range(batch_size)]
            inputs, targets, mask = collate_examples(
                batch, tokenizer, sequence_length, device,
                dynamic_padding=True, equal_example_weight=equal_example_weight,
            )
            loss = model(inputs, targets, loss_mask=mask)["loss"]
            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Non-finite instruction validation loss encountered.")
            losses.append(float(loss.item()))
    return sum(losses) / len(losses)


@torch.no_grad()
def estimate_instruction_loss(
    model: LoeLM,
    rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    batch_size: int,
    sequence_length: int,
    batches: int,
    device: torch.device,
    equal_example_weight: bool = False,
) -> float:
    was_training = model.training
    model.eval()
    try:
        return _eval_subset_loss(
            model, rows, tokenizer, batch_size=batch_size,
            sequence_length=sequence_length, batches=batches, device=device,
            equal_example_weight=equal_example_weight,
        )
    finally:
        model.train(was_training)


@torch.no_grad()
def estimate_split_validation_losses(
    model: LoeLM,
    validation_rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    batch_size: int,
    sequence_length: int,
    batches: int,
    device: torch.device,
    equal_example_weight: bool = False,
    conversation_val_weight: float = 0.5,
) -> dict[str, float]:
    """Track arithmetic and conversation validation losses separately."""
    was_training = model.training
    model.eval()
    try:
        arith_rows = [r for r in validation_rows if r.get("task") != "conversation"]
        conv_rows = [r for r in validation_rows if r.get("task") == "conversation"]
        metrics: dict[str, float] = {}
        if arith_rows:
            metrics["arithmetic"] = _eval_subset_loss(
                model, arith_rows, tokenizer, batch_size=batch_size,
                sequence_length=sequence_length, batches=batches, device=device,
                seed=2027, equal_example_weight=equal_example_weight,
            )
        if conv_rows:
            metrics["conversation"] = _eval_subset_loss(
                model, conv_rows, tokenizer, batch_size=batch_size,
                sequence_length=sequence_length, batches=batches, device=device,
                seed=2028, equal_example_weight=equal_example_weight,
            )
        if "arithmetic" in metrics and "conversation" in metrics:
            w = conversation_val_weight
            metrics["combined"] = (1.0 - w) * metrics["arithmetic"] + w * metrics["conversation"]
        elif "arithmetic" in metrics:
            metrics["combined"] = metrics["arithmetic"]
        else:
            metrics["combined"] = metrics["conversation"]
        return metrics
    finally:
        model.train(was_training)


def train(args: argparse.Namespace, *, experimental_only: bool = False) -> Path:
    if args.steps <= 0 or args.batch_size <= 0 or args.eval_interval <= 0 or args.eval_batches <= 0:
        raise ValueError("steps, batch_size, eval_interval, and eval_batches must be positive.")
    if args.learning_rate <= 0:
        raise ValueError("learning_rate must be positive.")
    conversation_fraction = getattr(args, "conversation_fraction", 0.125)
    balance_operations = getattr(args, "balance_operations", False)
    operation_weights = parse_operation_weights(getattr(args, "operation_weights", None))
    equal_example_weight = getattr(args, "equal_example_weight", False)
    warmup_steps = getattr(args, "warmup_steps", 0)
    cosine_lr = getattr(args, "cosine_lr", False)
    min_lr_ratio = getattr(args, "min_lr_ratio", 0.1)
    weight_decay = getattr(args, "weight_decay", 0.01)
    dropout = getattr(args, "dropout", None)
    conv_val_weight = getattr(args, "conversation_val_weight", 0.5)
    if not 0.0 <= conversation_fraction < 1.0:
        raise ValueError("conversation_fraction must be in [0, 1).")
    if warmup_steps < 0 or weight_decay < 0:
        raise ValueError("warmup_steps and weight_decay cannot be negative.")
    if not 0.0 <= min_lr_ratio <= 1.0:
        raise ValueError("min_lr_ratio must be in [0, 1].")
    if not 0.0 <= conv_val_weight <= 1.0:
        raise ValueError("conversation_val_weight must be in [0, 1].")

    reject_evaluation_training_input(args.train_data, "fine-tuning dataset")
    reject_evaluation_training_input(args.validation_data, "fine-tuning validation dataset")
    if experimental_only:
        args.output = require_output_under(EXPERIMENTAL_RUN_ROOT, args.output)
        if args.base_checkpoint.expanduser().resolve().is_relative_to(EXPERIMENTAL_RUN_ROOT.resolve()):
            if not args.base_checkpoint.is_file():
                raise FileNotFoundError(f"Experimental base checkpoint not found: {args.base_checkpoint}")
        else:
            reject_experimental_training_input(args.base_checkpoint, "experimental fine-tuning base checkpoint")
    else:
        reject_experimental_training_input(args.train_data, "production fine-tuning dataset")
        reject_experimental_training_input(args.validation_data, "production fine-tuning validation dataset")
        reject_experimental_training_input(args.base_checkpoint, "production fine-tuning base checkpoint")
    if args.output.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing checkpoint: {args.output}. Choose a new candidate path."
        )
    data_manifest = getattr(args, "data_manifest", None)
    if data_manifest is None:
        raise ValueError("--data-manifest is required for reproducible fine-tuning.")
    if not data_manifest.is_file():
        raise FileNotFoundError(f"Fine-tuning source manifest was not found: {data_manifest}")
    validate_english_manifest(data_manifest)
    training_data_sha256 = sha256_file(args.train_data)
    validation_data_sha256 = sha256_file(args.validation_data)
    data_manifest_sha256 = sha256_file(data_manifest)
    base_checkpoint_sha256 = sha256_file(args.base_checkpoint)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device(args.device)
    checkpoint = torch.load(args.base_checkpoint, map_location="cpu", weights_only=True)
    base_is_isolated_experiment = args.base_checkpoint.expanduser().resolve().is_relative_to(EXPERIMENTAL_RUN_ROOT.resolve())
    if not (experimental_only and base_is_isolated_experiment and checkpoint.get("experimental_only") is True):
        reject_experimental_checkpoint(checkpoint)
    if checkpoint.get("model_type") != "LoeLM":
        raise ValueError("Base checkpoint is not a LoeLM checkpoint.")
    model = LoeLM.from_checkpoint(str(args.base_checkpoint), map_location="cpu")
    if dropout is not None:
        set_model_dropout(model, dropout)
    tokenizer = tokenizer_from_config(checkpoint.get("tokenizer_config"))
    if args.sequence_length > model.config.max_sequence_length:
        raise ValueError("Fine-tune sequence length exceeds the base model context window.")
    train_rows = pretokenize_rows(read_jsonl(args.train_data), tokenizer, args.sequence_length)
    validation_rows = pretokenize_rows(
        read_jsonl(args.validation_data), tokenizer, args.sequence_length
    )
    model = model.to(device)
    optimizer = build_optimizer(
        model, learning_rate=args.learning_rate, weight_decay=weight_decay
    )
    prior_steps = int(checkpoint.get("training_steps", 0))
    initial_metrics = estimate_split_validation_losses(
        model, validation_rows, tokenizer, batch_size=args.batch_size,
        sequence_length=args.sequence_length, batches=args.eval_batches, device=device,
        equal_example_weight=equal_example_weight,
        conversation_val_weight=conv_val_weight,
    )
    best_validation_loss = initial_metrics["combined"]
    best_metrics = dict(initial_metrics)
    best_step = prior_steps
    best_state = {key: value.detach().cpu().clone()
                  for key, value in model.state_dict().items()}

    def _fmt_metrics(m: dict[str, float]) -> str:
        parts = []
        if "arithmetic" in m:
            parts.append(f"arith {m['arithmetic']:.4f}")
        if "conversation" in m:
            parts.append(f"conv {m['conversation']:.4f}")
        parts.append(f"combined {m['combined']:.4f}")
        return " | ".join(parts)

    print(f"Base checkpoint: {args.base_checkpoint}")
    print(f"Training examples: {len(train_rows):,}; validation examples: {len(validation_rows):,}")
    print(f"Conversation sampling fraction: {conversation_fraction:.1%} (when available)")
    print(f"Balance operations: {balance_operations} | Operation weights: {operation_weights} | Equal example weight: {equal_example_weight}")
    print(f"LR: {args.learning_rate} | cosine: {cosine_lr} | warmup: {warmup_steps} | dropout: {model.config.dropout}")
    print(f"Trainable parameters: {model.count_parameters():,}")
    print(f"Starting val loss | {_fmt_metrics(initial_metrics)}")
    started = time.time()
    for step in range(1, args.steps + 1):
        current_lr = get_scheduled_lr(
            step, args.steps, args.learning_rate,
            warmup_steps=warmup_steps, cosine_lr=cosine_lr, min_lr_ratio=min_lr_ratio,
        )
        for group in optimizer.param_groups:
            group["lr"] = current_lr
        model.train()
        batch = sample_training_batch(
            train_rows, args.batch_size, random, conversation_fraction,
            balance_operations=balance_operations,
            operation_weights=operation_weights,
        )
        inputs, targets, mask = collate_examples(
            batch, tokenizer, args.sequence_length, device,
            dynamic_padding=True, equal_example_weight=equal_example_weight,
        )
        optimizer.zero_grad(set_to_none=True)
        loss = model(inputs, targets, loss_mask=mask)["loss"]
        if loss is None or not torch.isfinite(loss):
            raise RuntimeError(f"Invalid instruction loss at step {step}.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        if step % args.eval_interval == 0 or step == args.steps:
            val_metrics = estimate_split_validation_losses(
                model, validation_rows, tokenizer, batch_size=args.batch_size,
                sequence_length=args.sequence_length, batches=args.eval_batches, device=device,
                equal_example_weight=equal_example_weight,
                conversation_val_weight=conv_val_weight,
            )
            global_step = prior_steps + step
            print(f"Step {global_step:>6} | lr {current_lr:.2e} | val {_fmt_metrics(val_metrics)}")
            if val_metrics["combined"] < best_validation_loss:
                best_validation_loss = val_metrics["combined"]
                best_metrics = dict(val_metrics)
                best_step = global_step
                best_state = {key: value.detach().cpu().clone()
                              for key, value in model.state_dict().items()}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    saved_config = dict(checkpoint["config"])
    saved_config["dropout"] = model.config.dropout
    output_checkpoint = {
        "model_type": "LoeLM",
        "config": saved_config,
        "model_state_dict": best_state,
        "tokenizer_config": checkpoint.get("tokenizer_config", {"type": "byte"}),
        "experimental_only": bool(experimental_only),
        "production_approval": False if experimental_only else checkpoint.get("production_approval", False),
        "deployment_authorized": False if experimental_only else checkpoint.get("deployment_authorized", False),
        "training_steps": prior_steps + args.steps,
        "steps_this_run": args.steps,
        "best_step": best_step,
        "best_checkpoint_step": best_step,
        "best_validation_loss": best_validation_loss,
        "best_validation_metrics": best_metrics,
        "fine_tune_task": "instruction-response loss masking; only assistant tokens scored",
        "base_checkpoint": str(args.base_checkpoint),
        "base_checkpoint_sha256": base_checkpoint_sha256,
        "training_data_path": str(args.train_data),
        "training_data_sha256": training_data_sha256,
        "validation_data_path": str(args.validation_data),
        "validation_data_sha256": validation_data_sha256,
        "data_manifest_path": str(data_manifest) if data_manifest else None,
        "data_manifest_sha256": data_manifest_sha256,
        "code_revision": repository_revision(),
        "learning_rate": args.learning_rate,
        "training_config": {
            "batch_size": args.batch_size,
            "sequence_length": args.sequence_length,
            "eval_interval": args.eval_interval,
            "eval_batches": args.eval_batches,
            "conversation_fraction": conversation_fraction,
            "seed": args.seed,
            "device": str(device),
        },
        "training_examples": len(train_rows),
        "validation_examples": len(validation_rows),
        "training_options": {
            "learning_rate": args.learning_rate,
            "warmup_steps": warmup_steps,
            "cosine_lr": cosine_lr,
            "min_lr_ratio": min_lr_ratio,
            "weight_decay": weight_decay,
            "dropout": model.config.dropout,
            "conversation_fraction": conversation_fraction,
            "balance_operations": balance_operations,
            "operation_weights": operation_weights,
            "equal_example_weight": equal_example_weight,
            "conversation_val_weight": conv_val_weight,
        },
        "seed": args.seed,
    }
    torch.save(output_checkpoint, args.output)
    if best_state is None:
        raise RuntimeError("Training completed without a validation checkpoint.")
    save_last = getattr(args, "save_last", None)
    if save_last is not None:
        save_last.parent.mkdir(parents=True, exist_ok=True)
        last_checkpoint = {
            "model_type": "LoeLM",
            "config": saved_config,
            "model_state_dict": {k: v.detach().cpu().clone() for k, v in model.state_dict().items()},
            "tokenizer_config": checkpoint.get("tokenizer_config", {"type": "byte"}),
            "experimental_only": bool(experimental_only),
            "production_approval": False if experimental_only else checkpoint.get("production_approval", False),
            "deployment_authorized": False if experimental_only else checkpoint.get("deployment_authorized", False),
            "training_steps": prior_steps + args.steps,
            "steps_this_run": args.steps,
            "best_step": prior_steps + args.steps,
            "best_validation_loss": val_metrics["combined"],
            "best_validation_metrics": dict(val_metrics),
            "fine_tune_task": "instruction-response loss masking; only assistant tokens scored",
            "base_checkpoint": str(args.base_checkpoint),
            "training_examples": len(train_rows),
            "validation_examples": len(validation_rows),
            "training_options": output_checkpoint["training_options"],
            "seed": args.seed,
        }
        torch.save(last_checkpoint, save_last)
        print(f"Final-step checkpoint saved to: {save_last}")
    print(f"Best instruction-tuned checkpoint: {args.output}")
    print(f"Best val loss | {_fmt_metrics(best_metrics)} at step {best_step}")
    print(f"Fine-tuning finished in {time.time() - started:.1f} seconds.")
    print("This model is a research candidate, not a general-purpose assistant.")
    return args.output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-checkpoint", type=Path, required=True)
    parser.add_argument("--train-data", type=Path, required=True)
    parser.add_argument("--validation-data", type=Path, required=True)
    parser.add_argument("--data-manifest", type=Path, required=True,
                        help="Required source/licence manifest or report for the instruction data.")
    parser.add_argument("--output", type=Path, default=Path("loelm/checkpoints/loelm-instruct.pt"))
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--sequence-length", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--warmup-steps", type=int, default=0)
    parser.add_argument("--cosine-lr", action="store_true")
    parser.add_argument("--min-lr-ratio", type=float, default=0.1)
    parser.add_argument("--dropout", type=float)
    parser.add_argument("--conversation-fraction", type=float, default=0.125,
                        help="Per-batch fraction reserved for conversation samples when present.")
    parser.add_argument("--conversation-val-weight", type=float, default=0.5,
                        help="Weight on conversation val loss when choosing best checkpoint.")
    parser.add_argument("--balance-operations", action="store_true",
                        help="Sample +, -, *, / uniformly inside each batch.")
    parser.add_argument("--operation-weights", type=str,
                        help="Optional per-operation sampling weights, e.g. '+:1,-:1,*:2,/:3'.")
    parser.add_argument("--equal-example-weight", action="store_true",
                        help="Normalize loss weights per example so short chat replies are not drowned out.")
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=20)
    parser.add_argument("--save-last", type=Path,
                        help="Optional path to also save the final-step checkpoint for comparison.")
    parser.add_argument("--seed", type=int, default=8103)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--experimental-only", action="store_true",
                        help="Mark the result experimental-only and require output under loelm/experimental_runs/.")
    args = parser.parse_args()
    try:
        train(args, experimental_only=args.experimental_only)
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM fine-tuning error: {error}") from error


if __name__ == "__main__":
    main()
