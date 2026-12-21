"""Run independent, privacy-conscious LoeLM generation checks on its own checkpoint.

Usage (from the repository root):
    LOELM_CHECKPOINT_PATH=... python -m loelm.hard_check

This reports raw model output, token IDs, EOS position, latency, and mechanical
signals. Non-empty output is not proof of answer quality; review the generated
text and diagnostics before treating a case as passing.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import torch

from loelm.checkpoint_guard import reject_experimental_checkpoint, require_pt_checkpoint
from loelm.conversation_format import format_assistant_prompt
from loelm.generation_budget import bound_generation_budget, fit_prompt_to_context
from loelm.model import LoeLM
from loelm.quality_diagnostics import build_inference_diagnostics, diagnose_generated_text
from loelm.tokenizer import tokenizer_from_checkpoint


PROMPTS = [
    ("greeting", "Hi."),
    ("general_knowledge", "What is the capital of France?"),
    ("writing_request", "Write a two-sentence thank-you note to a helpful teacher."),
    (
        "web_evidence_prompt",
        "Web: Test evidence: The sample library is at 10 Example Street.\n"
        "User: Where is the sample library? Use the supplied web evidence.\nAssistant:",
    ),
]


def run() -> dict:
    checkpoint_setting = os.getenv("LOELM_CHECKPOINT_PATH", "").strip()
    checkpoint_path = require_pt_checkpoint(Path(checkpoint_setting) if checkpoint_setting else None)
    checkpoint_hash = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()
    metadata = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    reject_experimental_checkpoint(metadata)
    torch.set_num_threads(max(1, int(os.getenv("LOELM_TORCH_THREADS", "2"))))
    model = LoeLM.from_checkpoint(str(checkpoint_path), map_location="cpu")
    model.eval()
    tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    if tokenizer.vocab_size != model.config.vocab_size:
        raise RuntimeError("Checkpoint model and tokenizer vocabulary sizes differ.")

    cases = []
    for case_name, raw_prompt in PROMPTS:
        prompt = raw_prompt if raw_prompt.startswith("Web:") else format_assistant_prompt(raw_prompt)
        full_prompt_ids = tokenizer.encode(prompt, add_bos=True)
        prompt_ids = fit_prompt_to_context(
            full_prompt_ids,
            tokenizer.bos_token_id,
            model.config.max_sequence_length,
            reserved_generation_tokens=min(32, model.config.max_sequence_length - 1),
        )
        budget = bound_generation_budget(48, len(prompt_ids), model.config.max_sequence_length)
        started = time.perf_counter()
        try:
            with torch.inference_mode():
                output = model.generate(
                    torch.tensor([prompt_ids], dtype=torch.long),
                    max_new_tokens=budget,
                    min_new_tokens=min(8, budget),
                    temperature=0.2,
                    top_k=10,
                    eos_token_id=tokenizer.eos_token_id,
                )
            token_ids = output[0, len(prompt_ids):].tolist()
            eos_position = token_ids.index(tokenizer.eos_token_id) if tokenizer.eos_token_id in token_ids else None
            decoded = tokenizer.decode(token_ids).strip()
            signals = diagnose_generated_text(decoded) if decoded else {
                "reliability_status": "empty-output", "signals": ["empty-output"]
            }
            cases.append({
                "case": case_name,
                "status": "nonempty" if decoded else "empty",
                "generated_token_ids": token_ids,
                "decoded_output": decoded,
                "eos_position_zero_based": eos_position,
                "prompt_tokens_before_truncation": len(full_prompt_ids),
                "prompt_tokens_used": len(prompt_ids),
                "generation_token_budget": budget,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                "diagnostics": signals,
            })
        except Exception as error:  # report exact failure class, never prompt or internals
            cases.append({
                "case": case_name,
                "status": "error",
                "error_type": type(error).__name__,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            })
    return {
        "checkpoint_sha256": checkpoint_hash,
        "model_context_tokens": model.config.max_sequence_length,
        "model_vocab_size": model.config.vocab_size,
        "tokenizer_vocab_size": tokenizer.vocab_size,
        "cases": cases,
        "interpretation": "Nonempty and mechanically clean output is not a semantic quality pass; review each answer.",
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
