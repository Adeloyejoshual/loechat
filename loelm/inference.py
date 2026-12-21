"""HTTP inference API for the independently trained LoeLM checkpoint."""
from __future__ import annotations
import os
import secrets
import hashlib
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
import torch
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

try:
    from .checkpoint_guard import reject_experimental_checkpoint, require_pt_checkpoint
    from .model import LoeLM
    from .conversation_format import format_assistant_prompt
    from .tokenizer import tokenizer_from_checkpoint
    from .quality_diagnostics import build_inference_diagnostics, diagnose_generated_text
    from .generation_budget import bound_generation_budget, fit_prompt_to_context
except ImportError:
    from checkpoint_guard import reject_experimental_checkpoint, require_pt_checkpoint
    from model import LoeLM
    from conversation_format import format_assistant_prompt
    from tokenizer import tokenizer_from_checkpoint
    from quality_diagnostics import build_inference_diagnostics, diagnose_generated_text
    from generation_budget import bound_generation_budget, fit_prompt_to_context

_checkpoint_setting = os.getenv("LOELM_CHECKPOINT_PATH", "").strip()
# No checkpoint is implicitly approved: explicitly select one for research use.
CHECKPOINT_PATH = Path(_checkpoint_setting).expanduser() if _checkpoint_setting else None

class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)
    max_new_tokens: int = Field(default=120, ge=1, le=200)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    top_k: int = Field(default=10, ge=1, le=100000)

class GenerateResponse(BaseModel):
    success: bool
    model: str
    experiment_label: str
    checkpoint_sha256: str
    text: str
    generated_tokens: int
    diagnostics: dict

EXPERIMENT_LABEL = os.getenv("LOELM_EXPERIMENT_LABEL", "unlabeled").strip() or "unlabeled"
ALLOW_EXPERIMENTAL_STAGING = os.getenv("LOELM_ALLOW_EXPERIMENTAL_STAGING", "").strip() == "1"
EXPECTED_CHECKPOINT_SHA256 = os.getenv("LOELM_EXPECTED_CHECKPOINT_SHA256", "").strip().lower()

@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.getenv("LOELM_API_KEY", "").strip()
    if len(api_key) < 32:
        raise RuntimeError("LOELM_API_KEY must be configured with at least 32 characters.")
    checkpoint_path = require_pt_checkpoint(CHECKPOINT_PATH)
    checkpoint_sha256 = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()
    if EXPECTED_CHECKPOINT_SHA256 and not secrets.compare_digest(checkpoint_sha256, EXPECTED_CHECKPOINT_SHA256):
        raise RuntimeError("Selected LoeLM checkpoint SHA-256 does not match LOELM_EXPECTED_CHECKPOINT_SHA256.")
    checkpoint_metadata = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    if checkpoint_metadata.get("experimental_only") is True:
        if not (ALLOW_EXPERIMENTAL_STAGING and "STAGING" in EXPERIMENT_LABEL.upper()):
            reject_experimental_checkpoint(checkpoint_metadata)
        if not re.fullmatch(r"[a-f0-9]{64}", EXPECTED_CHECKPOINT_SHA256):
            raise RuntimeError("Experimental staging requires an explicit expected checkpoint SHA-256.")
    else:
        reject_experimental_checkpoint(checkpoint_metadata)
    torch.set_num_threads(max(1, int(os.getenv("LOELM_TORCH_THREADS", "2"))))
    app.state.model = LoeLM.from_checkpoint(str(checkpoint_path), map_location="cpu")
    app.state.model.eval()
    app.state.tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    if app.state.tokenizer.vocab_size != app.state.model.config.vocab_size:
        raise RuntimeError("Checkpoint model and bundled tokenizer vocabulary sizes differ.")
    app.state.api_key = api_key
    app.state.checkpoint_sha256 = checkpoint_sha256
    app.state.checkpoint_metadata = checkpoint_metadata
    yield
    app.state.model = None
    app.state.tokenizer = None

app = FastAPI(title="LoeLM Inference API", version="0.1.0", lifespan=lifespan)

def verify_api_key(x_loelm_api_key: str | None = Header(default=None, alias="X-LoeLM-API-Key")):
    configured_key = getattr(app.state, "api_key", "")
    if not x_loelm_api_key or not secrets.compare_digest(x_loelm_api_key, configured_key):
        raise HTTPException(status_code=401, detail="Invalid model service credentials.")

@app.get("/health")
def health():
    model_loaded = getattr(app.state, "model", None) is not None
    model = getattr(app.state, "model", None)
    tokenizer = getattr(app.state, "tokenizer", None)
    return {"success": model_loaded, "service": "LoeLM Inference API", "model": "LoeLM",
            "experiment_label": EXPERIMENT_LABEL,
            "checkpoint": CHECKPOINT_PATH.name if CHECKPOINT_PATH else None,
            "checkpoint_sha256": getattr(app.state, "checkpoint_sha256", None),
            "vocab_size": tokenizer.vocab_size if tokenizer else None,
            "max_sequence_length": model.config.max_sequence_length if model else None,
            "status": "ready" if model_loaded else "loading"}

@app.get("/ready")
def readiness():
    ready = getattr(app.state, "model", None) is not None and getattr(app.state, "tokenizer", None) is not None
    return {"success": ready, "status": "ready" if ready else "not_ready",
            "checkpoint_sha256": getattr(app.state, "checkpoint_sha256", None)}

@app.post("/generate", response_model=GenerateResponse, dependencies=[Depends(verify_api_key)])
def generate(request: GenerateRequest):
    model = getattr(app.state, "model", None)
    tokenizer = getattr(app.state, "tokenizer", None)
    if model is None or tokenizer is None:
        raise HTTPException(status_code=503, detail={"code": "LOELM_NOT_READY", "message": "LoeLM is not ready."})
    formatted_prompt = format_assistant_prompt(request.prompt)
    full_prompt_ids = tokenizer.encode(formatted_prompt, add_bos=True)
    if not full_prompt_ids:
        full_prompt_ids = [tokenizer.bos_token_id]
    prompt_ids = fit_prompt_to_context(
        full_prompt_ids,
        tokenizer.bos_token_id,
        model.config.max_sequence_length,
        reserved_generation_tokens=min(32, model.config.max_sequence_length - 1),
    )
    input_tensor = torch.tensor([prompt_ids], dtype=torch.long)
    effective_max_new_tokens = bound_generation_budget(
        request.max_new_tokens, len(prompt_ids), model.config.max_sequence_length
    )
    started = time.perf_counter()
    try:
        with torch.inference_mode():
            effective_temp = 1.0 if request.temperature == 0.0 else request.temperature
            effective_top_k = 1 if request.temperature == 0.0 else request.top_k
            output = model.generate(input_tensor, max_new_tokens=effective_max_new_tokens,
                temperature=effective_temp, top_k=effective_top_k,
                eos_token_id=tokenizer.eos_token_id,
                min_new_tokens=min(8, effective_max_new_tokens))
        new_token_ids = output[0, len(prompt_ids):].tolist()
        eos_reached = tokenizer.eos_token_id in new_token_ids
        eos_position = new_token_ids.index(tokenizer.eos_token_id) if eos_reached else None
        generated_text = tokenizer.decode(new_token_ids).strip()
    except Exception as error:
        error_name = type(error).__name__
        error_message = str(error).lower()
        oom_error = (
            "outofmemory" in error_name.lower()
            or "out of memory" in error_message
            or "cannot allocate memory" in error_message
            or "can't allocate memory" in error_message
        )
        failure_code = "LOELM_OUT_OF_MEMORY" if oom_error else "LOELM_GENERATION_EXCEPTION"
        # Keep exception details in service logs only; do not return prompt or tensor data.
        print(f"[loelm] Generation failed: {failure_code} ({error_name})")
        public_message = "LoeLM ran out of memory." if oom_error else "LoeLM generation failed."
        raise HTTPException(status_code=503 if oom_error else 500,
                            detail={"code": failure_code, "message": public_message}) from error
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    if not generated_text:
        print(
            "[loelm] Empty decoded output: "
            f"generated_tokens={len(new_token_ids)} eos_position={eos_position} "
            f"elapsed_ms={elapsed_ms} prompt_tokens={len(prompt_ids)} "
            f"generation_budget={effective_max_new_tokens}"
        )
        raise HTTPException(status_code=502, detail={
            "code": "LOELM_EMPTY_OUTPUT",
            "message": "LoeLM generated no visible text.",
            "generated_tokens": len(new_token_ids),
            "eos_position": eos_position,
            "latency_ms": elapsed_ms,
            "prompt_tokens_used": len(prompt_ids),
            "generation_budget": effective_max_new_tokens,
        })

    text_diagnostics = diagnose_generated_text(generated_text)
    diagnostics = build_inference_diagnostics(
        text_diagnostics,
        prompt_tokens_before_truncation=len(full_prompt_ids),
        prompt_tokens_used=len(prompt_ids),
        context_window_tokens=model.config.max_sequence_length,
        generated_tokens=len(new_token_ids),
        max_new_tokens=effective_max_new_tokens,
        max_new_tokens_requested=request.max_new_tokens,
        eos_reached=eos_reached,
        temperature_requested=request.temperature,
        temperature_used=effective_temp,
        top_k_requested=request.top_k,
        top_k_used=effective_top_k,
        latency_ms=elapsed_ms,
    )
    return GenerateResponse(success=True, model="LoeLM", experiment_label=EXPERIMENT_LABEL,
                            checkpoint_sha256=app.state.checkpoint_sha256,
                            text=generated_text, generated_tokens=len(new_token_ids),
                            diagnostics=diagnostics)
