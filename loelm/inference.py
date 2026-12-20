"""HTTP inference API for the independently trained LoeLM checkpoint."""
from __future__ import annotations
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
import torch
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

try:
    from .checkpoint_guard import reject_experimental_checkpoint, require_pt_checkpoint
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from checkpoint_guard import reject_experimental_checkpoint, require_pt_checkpoint
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint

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
    text: str
    generated_tokens: int

@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.getenv("LOELM_API_KEY", "").strip()
    if len(api_key) < 32:
        raise RuntimeError("LOELM_API_KEY must be configured with at least 32 characters.")
    checkpoint_path = require_pt_checkpoint(CHECKPOINT_PATH)
    checkpoint_metadata = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    reject_experimental_checkpoint(checkpoint_metadata)
    torch.set_num_threads(max(1, int(os.getenv("LOELM_TORCH_THREADS", "2"))))
    app.state.model = LoeLM.from_checkpoint(str(checkpoint_path), map_location="cpu")
    app.state.model.eval()
    app.state.tokenizer = tokenizer_from_checkpoint(checkpoint_path)
    app.state.api_key = api_key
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
    return {"success": model_loaded, "service": "LoeLM Inference API", "model": "LoeLM",
            "checkpoint": CHECKPOINT_PATH.name if CHECKPOINT_PATH else None,
            "status": "ready" if model_loaded else "loading"}

@app.post("/generate", response_model=GenerateResponse, dependencies=[Depends(verify_api_key)])
def generate(request: GenerateRequest):
    model = getattr(app.state, "model", None)
    tokenizer = getattr(app.state, "tokenizer", None)
    if model is None or tokenizer is None:
        raise HTTPException(status_code=503, detail="LoeLM is not ready.")
    prompt_ids = tokenizer.encode(request.prompt, add_bos=True)
    if not prompt_ids:
        prompt_ids = [tokenizer.bos_token_id]
    prompt_ids = prompt_ids[-(model.config.max_sequence_length - 1):]
    input_tensor = torch.tensor([prompt_ids], dtype=torch.long)
    try:
        with torch.inference_mode():
            effective_temp = 1.0 if request.temperature == 0.0 else request.temperature
            effective_top_k = 1 if request.temperature == 0.0 else request.top_k
            output = model.generate(input_tensor, max_new_tokens=request.max_new_tokens,
                temperature=effective_temp, top_k=effective_top_k,
                eos_token_id=tokenizer.eos_token_id)
        new_token_ids = output[0, len(prompt_ids):].tolist()
        generated_text = tokenizer.decode(new_token_ids).strip()
    except Exception as error:
        print(f"[loelm] Generation failed: {type(error).__name__}: {error}")
        raise HTTPException(status_code=500, detail="LoeLM generation failed.") from error
    return GenerateResponse(success=True, model="LoeLM", text=generated_text,
                            generated_tokens=len(new_token_ids))
