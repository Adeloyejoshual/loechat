"""Evaluate a trained LoeLM checkpoint on held-out text.

Example:
    python -m loelm.evaluate --data loelm/data/training.txt \
        --checkpoint loelm/checkpoints/loelm-small.pt
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import torch

try:
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint


def choose_device(requested: str) -> torch.device:
    if requested == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested, but no CUDA-enabled GPU is available.")
    return torch.device(requested)


def evaluate_tokens(model: LoeLM, tokens: torch.Tensor, device: torch.device) -> dict:
    """Calculate token-weighted next-token loss and perplexity on a token stream."""
    if tokens.ndim != 1:
        raise ValueError("Evaluation tokens must be a one-dimensional tensor.")
    if tokens.numel() < 2:
        raise ValueError("At least two tokens are required for evaluation.")

    sequence_length = model.config.max_sequence_length
    if tokens.numel() - 1 < 1:
        raise ValueError("Not enough tokens to form an input/target pair.")

    was_training = model.training
    model.eval()
    total_loss = 0.0
    total_targets = 0

    try:
        with torch.inference_mode():
            # Non-overlapping input windows; each target token is scored once.
            for start in range(0, tokens.numel() - 1, sequence_length):
                end = min(start + sequence_length, tokens.numel() - 1)
                input_ids = tokens[start:end].unsqueeze(0).to(device)
                target_ids = tokens[start + 1:end + 1].unsqueeze(0).to(device)
                output = model(input_ids, target_ids)
                loss = output["loss"]
                count = target_ids.numel()
                if loss is None or not torch.isfinite(loss):
                    raise RuntimeError("Model produced a non-finite evaluation loss.")
                total_loss += float(loss.item()) * count
                total_targets += count
    finally:
        model.train(was_training)

    mean_loss = total_loss / total_targets
    # Avoid overflow when a randomly initialized model has a very high loss.
    perplexity = math.exp(mean_loss) if mean_loss < 709 else float("inf")
    return {
        "tokens_evaluated": total_targets,
        "loss": mean_loss,
        "perplexity": perplexity,
    }


def evaluate_checkpoint(
    data_path: Path,
    checkpoint_path: Path,
    device: torch.device,
    *,
    full_data: bool = False,
) -> tuple[dict, LoeLM]:
    if not data_path.is_file():
        raise FileNotFoundError(f"Evaluation text file was not found: {data_path}")
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Model checkpoint was not found: {checkpoint_path}")

    text = data_path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError("Evaluation text file is empty.")

    tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    tokens = torch.tensor(tokenizer.encode_training_text(text), dtype=torch.long)
    split_at = int(tokens.numel() * 0.9)
    evaluation_tokens = tokens if full_data else tokens[split_at:]
    if evaluation_tokens.numel() < 2:
        raise ValueError("Corpus is too small to create the requested evaluation segment.")

    model = LoeLM.from_checkpoint(str(checkpoint_path), map_location=device).to(device)
    metrics = evaluate_tokens(model, evaluation_tokens, device)
    metrics["device"] = str(device)
    metrics["checkpoint"] = str(checkpoint_path)
    metrics["evaluation_split"] = (
        "full supplied corpus (dedicated held-out evaluation set)"
        if full_data else "last 10% of the supplied text"
    )
    return metrics, model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Measure LoeLM next-token loss and perplexity on held-out text."
    )
    parser.add_argument("--data", type=Path, required=True, help="UTF-8 evaluation corpus.")
    parser.add_argument("--checkpoint", type=Path, required=True, help="Trained LoeLM checkpoint.")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument(
        "--full-data", action="store_true",
        help="Score every token in a separate held-out corpus instead of its final 10%%.",
    )
    parser.add_argument(
        "--sample-prompt",
        default="",
        help="Optional text prompt for a short qualitative generation sample.",
    )
    parser.add_argument("--sample-tokens", type=int, default=80)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.sample_tokens < 0:
        raise SystemExit("--sample-tokens cannot be negative.")
    try:
        device = choose_device(args.device)
        metrics, model = evaluate_checkpoint(
            args.data, args.checkpoint, device, full_data=args.full_data
        )
        print(json.dumps(metrics, ensure_ascii=False, indent=2))

        if args.sample_prompt:
            tokenizer = tokenizer_from_checkpoint(args.checkpoint)
            prompt_ids = tokenizer.encode(args.sample_prompt, add_bos=True)
            prompt = torch.tensor([prompt_ids], dtype=torch.long, device=device)
            generated = model.generate(
                prompt,
                max_new_tokens=args.sample_tokens,
                eos_token_id=tokenizer.eos_token_id,
            )
            print("\n--- Generated sample (quality is not guaranteed) ---")
            print(tokenizer.decode(generated[0].tolist()))
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM evaluation error: {error}") from error


if __name__ == "__main__":
    main()
