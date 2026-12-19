"""Supervised fine-tuning with loss applied only to assistant response tokens."""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path
from typing import Any

import torch

try:
    from .data_isolation import reject_evaluation_training_input
    from .model import LoeLM
    from .run_metadata import repository_revision, sha256_file
    from .tokenizer import tokenizer_from_config
    from .validate_english_manifest import validate_english_manifest
except ImportError:
    from data_isolation import reject_evaluation_training_input
    from model import LoeLM
    from run_metadata import repository_revision, sha256_file
    from tokenizer import tokenizer_from_config
    from validate_english_manifest import validate_english_manifest


def read_jsonl(path: Path) -> list[dict[str, str]]:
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
    """Make shifted LM tensors and mask out prompt tokens from the loss."""
    if sequence_length < 8:
        raise ValueError("Instruction tuning sequence_length must be at least 8.")
    prefix_ids = tokenizer.encode(f"User: {prompt.strip()}\nAssistant:")
    answer_ids = tokenizer.encode(response.strip())
    if not answer_ids:
        raise ValueError("Instruction response encodes to no tokens.")

    # Keep answer supervision intact up to the available context, then preserve
    # the most relevant end of a long prompt (which includes the assistant cue).
    answer_ids = answer_ids[:sequence_length - 3]
    max_prefix = sequence_length - 1 - len(answer_ids)
    prefix_ids = prefix_ids[-max_prefix:]
    sequence = [tokenizer.bos_token_id, *prefix_ids, *answer_ids, tokenizer.eos_token_id]
    inputs = sequence[:-1]
    targets = sequence[1:]
    first_answer_target = len(prefix_ids)
    loss_mask = [0.0] * first_answer_target + [1.0] * (len(answer_ids) + 1)
    if not inputs or len(inputs) > sequence_length or len(inputs) != len(loss_mask):
        raise RuntimeError("Internal instruction encoding length invariant failed.")
    return inputs, targets, loss_mask


def sample_training_batch(rows: list[dict[str, str]], batch_size: int,
                          rng: random.Random, conversation_fraction: float = 0.125
                          ) -> list[dict[str, str]]:
    """Prevent rare chat examples being drowned out by a large synthetic task."""
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault(row.get("task", "other"), []).append(row)
    if len(groups) < 2 or "conversation" not in groups:
        return [rows[rng.randrange(len(rows))] for _ in range(batch_size)]
    if not 0.0 <= conversation_fraction < 1.0:
        raise ValueError("conversation_fraction must be in [0, 1).")
    conversation_count = (
        0 if conversation_fraction == 0 else
        min(batch_size - 1, max(1, round(batch_size * conversation_fraction)))
    )
    batch = [groups["conversation"][rng.randrange(len(groups["conversation"]))]
             for _ in range(conversation_count)]
    other_rows = [row for task, task_rows in groups.items() if task != "conversation"
                  for row in task_rows]
    batch.extend(other_rows[rng.randrange(len(other_rows))]
                 for _ in range(batch_size - conversation_count))
    rng.shuffle(batch)
    return batch


def collate_examples(rows: list[dict[str, str]], tokenizer: Any,
                     sequence_length: int, device: torch.device):
    batch_size = len(rows)
    inputs = torch.full((batch_size, sequence_length), tokenizer.pad_token_id,
                        dtype=torch.long)
    targets = torch.full_like(inputs, tokenizer.pad_token_id)
    loss_mask = torch.zeros((batch_size, sequence_length), dtype=torch.float32)
    for index, row in enumerate(rows):
        x, y, mask = encode_instruction(row["prompt"], row["response"],
                                         tokenizer, sequence_length)
        length = len(x)
        inputs[index, :length] = torch.tensor(x, dtype=torch.long)
        targets[index, :length] = torch.tensor(y, dtype=torch.long)
        loss_mask[index, :length] = torch.tensor(mask, dtype=torch.float32)
    return inputs.to(device), targets.to(device), loss_mask.to(device)


@torch.no_grad()
def estimate_instruction_loss(model: LoeLM, rows: list[dict[str, str]], tokenizer: Any,
                              *, batch_size: int, sequence_length: int,
                              batches: int, device: torch.device) -> float:
    was_training = model.training
    model.eval()
    rng = random.Random(2027)
    losses = []
    try:
        for _ in range(batches):
            batch = [rows[rng.randrange(len(rows))] for _ in range(batch_size)]
            inputs, targets, mask = collate_examples(batch, tokenizer, sequence_length, device)
            output = model(inputs, targets, loss_mask=mask)
            loss = output["loss"]
            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Non-finite instruction validation loss encountered.")
            losses.append(float(loss.item()))
    finally:
        model.train(was_training)
    return sum(losses) / len(losses)


def train(args: argparse.Namespace) -> Path:
    if args.steps <= 0 or args.batch_size <= 0 or args.eval_interval <= 0 or args.eval_batches <= 0:
        raise ValueError("steps, batch_size, eval_interval, and eval_batches must be positive.")
    if args.learning_rate <= 0:
        raise ValueError("learning_rate must be positive.")
    conversation_fraction = getattr(args, "conversation_fraction", 0.125)
    if not 0.0 <= conversation_fraction < 1.0:
        raise ValueError("conversation_fraction must be in [0, 1).")

    reject_evaluation_training_input(args.train_data, "fine-tuning dataset")
    reject_evaluation_training_input(args.validation_data, "fine-tuning validation dataset")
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
    if checkpoint.get("model_type") != "LoeLM":
        raise ValueError("Base checkpoint is not a LoeLM checkpoint.")
    model = LoeLM.from_checkpoint(str(args.base_checkpoint), map_location="cpu")
    tokenizer = tokenizer_from_config(checkpoint.get("tokenizer_config"))
    if args.sequence_length > model.config.max_sequence_length:
        raise ValueError("Fine-tune sequence length exceeds the base model context window.")
    train_rows = read_jsonl(args.train_data)
    validation_rows = read_jsonl(args.validation_data)
    model = model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=0.01)
    prior_steps = int(checkpoint.get("training_steps", 0))
    initial_val = estimate_instruction_loss(
        model, validation_rows, tokenizer, batch_size=args.batch_size,
        sequence_length=args.sequence_length, batches=args.eval_batches, device=device,
    )
    best_validation_loss = initial_val
    best_step = prior_steps
    best_state = {key: value.detach().cpu().clone()
                  for key, value in model.state_dict().items()}

    print(f"Base checkpoint: {args.base_checkpoint}")
    print(f"Training examples: {len(train_rows):,}; validation examples: {len(validation_rows):,}")
    print(f"Conversation sampling fraction: {conversation_fraction:.1%} (when available)")
    print(f"Trainable parameters: {model.count_parameters():,}")
    print(f"Starting assistant-target loss: {initial_val:.4f}")
    started = time.time()
    for step in range(1, args.steps + 1):
        model.train()
        batch = sample_training_batch(
            train_rows, args.batch_size, random, conversation_fraction
        )
        inputs, targets, mask = collate_examples(batch, tokenizer, args.sequence_length, device)
        optimizer.zero_grad(set_to_none=True)
        loss = model(inputs, targets, loss_mask=mask)["loss"]
        if loss is None or not torch.isfinite(loss):
            raise RuntimeError(f"Invalid instruction loss at step {step}.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        if step % args.eval_interval == 0 or step == args.steps:
            val = estimate_instruction_loss(
                model, validation_rows, tokenizer, batch_size=args.batch_size,
                sequence_length=args.sequence_length, batches=args.eval_batches, device=device,
            )
            global_step = prior_steps + step
            print(f"Step {global_step:>6} | assistant-target validation loss {val:.4f}")
            if val < best_validation_loss:
                best_validation_loss = val
                best_step = global_step
                best_state = {key: value.detach().cpu().clone()
                              for key, value in model.state_dict().items()}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    output_checkpoint = {
        "model_type": "LoeLM",
        "config": checkpoint["config"],
        "model_state_dict": best_state,
        "tokenizer_config": checkpoint.get("tokenizer_config", {"type": "byte"}),
        "training_steps": prior_steps + args.steps,
        "steps_this_run": args.steps,
        "best_step": best_step,
        "best_checkpoint_step": best_step,
        "best_validation_loss": best_validation_loss,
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
        "seed": args.seed,
    }
    torch.save(output_checkpoint, args.output)
    print(f"Best instruction-tuned checkpoint: {args.output}")
    print(f"Best assistant-target validation loss: {best_validation_loss:.4f} at step {best_step}")
    print(f"Fine-tuning finished in {time.time() - started:.1f} seconds.")
    print("This narrow pilot is not a general-purpose reasoning model.")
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
    parser.add_argument("--conversation-fraction", type=float, default=0.125,
                        help="Per-batch fraction reserved for conversation samples when present.")
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=20)
    parser.add_argument("--seed", type=int, default=8103)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    try:
        train(args)
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM fine-tuning error: {error}") from error


if __name__ == "__main__":
    main()
