"""Evaluate a trained LoeLM checkpoint on held-out text.

Example:
    python -m loelm.evaluate --data loelm/data/training.txt \
        --checkpoint loelm/checkpoints/loelm-small.pt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path

import torch

try:
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint


def _read_env_file_value(path: Path, name: str) -> str | None:
    """Read one simple KEY=value entry without executing shell syntax."""
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[len("export "):].lstrip()
        key, separator, value = stripped.partition("=")
        if separator and key.strip() == name:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            return value or None
    return None


def resolve_checkpoint_path(
    explicit_path: Path | None,
    *,
    env_file: Path = Path(".env"),
    environ: dict[str, str] | None = None,
) -> tuple[Path, str]:
    """Resolve the checkpoint in explicit CLI > process env > .env order."""
    environment = os.environ if environ is None else environ
    if explicit_path is not None:
        candidate = explicit_path.expanduser()
        source = "--checkpoint"
    else:
        configured = environment.get("LOELM_CHECKPOINT_PATH", "").strip()
        source = "LOELM_CHECKPOINT_PATH environment variable"
        if not configured:
            configured = _read_env_file_value(env_file, "LOELM_CHECKPOINT_PATH") or ""
            source = str(env_file)
        if not configured:
            raise ValueError(
                "No checkpoint selected. Pass --checkpoint or set LOELM_CHECKPOINT_PATH "
                "in the environment or .env file."
            )
        candidate = Path(configured).expanduser()

    if candidate.suffix.lower() != ".pt":
        raise ValueError("Evaluation checkpoint must be a LoeLM .pt file, not a dataset or manifest.")
    if not candidate.is_file():
        raise FileNotFoundError(
            f"Selected checkpoint from {source} does not exist locally: {candidate}. "
            "Pass --checkpoint with the local file for offline evaluation."
        )
    return candidate.resolve(), source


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
    checkpoint_source: str | None = None,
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
    checkpoint_bytes = checkpoint_path.read_bytes()
    checkpoint_metadata = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    metrics["device"] = str(device)
    metrics["checkpoint"] = str(checkpoint_path.resolve())
    metrics["checkpoint_source"] = checkpoint_source or "explicit function argument"
    metrics["checkpoint_sha256"] = hashlib.sha256(checkpoint_bytes).hexdigest()
    metrics["evaluation_data_sha256"] = hashlib.sha256(data_path.read_bytes()).hexdigest()
    metrics["checkpoint_experimental_only"] = checkpoint_metadata.get("experimental_only") is True
    metrics["checkpoint_training_scope"] = checkpoint_metadata.get("training_scope")
    metrics["checkpoint_production_approval"] = checkpoint_metadata.get("production_approval")
    metrics["checkpoint_training_data_sha256"] = checkpoint_metadata.get("training_data_sha256")
    metrics["checkpoint_training_manifest_sha256"] = checkpoint_metadata.get("data_manifest_sha256")
    metrics["checkpoint_training_steps"] = checkpoint_metadata.get("training_steps")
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
    parser.add_argument(
        "--checkpoint", type=Path,
        help="Local LoeLM .pt checkpoint. Defaults to LOELM_CHECKPOINT_PATH, then .env.",
    )
    parser.add_argument("--env-file", type=Path, default=Path(".env"),
                        help="Environment file to read when no process variable or --checkpoint is supplied.")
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
        checkpoint_path, checkpoint_source = resolve_checkpoint_path(
            args.checkpoint, env_file=args.env_file
        )
        device = choose_device(args.device)
        metrics, model = evaluate_checkpoint(
            args.data,
            checkpoint_path,
            device,
            full_data=args.full_data,
            checkpoint_source=checkpoint_source,
        )
        metrics["interpretation"] = (
            "Next-token loss/perplexity on the selected text split are not measures of "
            "chat reliability, factuality, or safety. Review generated responses separately."
        )
        print(json.dumps(metrics, ensure_ascii=False, indent=2))

        if args.sample_prompt:
            tokenizer = tokenizer_from_checkpoint(checkpoint_path)
            prompt_ids = tokenizer.encode(args.sample_prompt, add_bos=True)
            prompt_ids = prompt_ids[-(model.config.max_sequence_length - 1):]
            prompt = torch.tensor([prompt_ids], dtype=torch.long, device=device)
            generated = model.generate(
                prompt,
                max_new_tokens=args.sample_tokens,
                eos_token_id=tokenizer.eos_token_id,
            )
            completion = generated[0, len(prompt_ids):].tolist()
            print("\n--- Generated completion (qualitative only; not a reliability score) ---")
            print(tokenizer.decode(completion))
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM evaluation error: {error}") from error


if __name__ == "__main__":
    main()
