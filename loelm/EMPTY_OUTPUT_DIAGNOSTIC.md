# LoeLM empty-output diagnostic (2026-12-21)

## Status

**Repair work implemented locally; production acceptance is not complete.** No live LoeLM URL/key is configured in this checkout, and PyTorch is not installed, so the four direct model prompts cannot be run here. The report distinguishes observed deployment evidence from the likely generation mechanism; it does not claim live resolution or semantic quality.

## Findings

### Observed deployment startup failure

The supplied Render log shows a native Python service (`/opt/render/project/src/loelm/inference.py`) starting with `LOELM_CHECKPOINT_PATH=/app/checkpoints/loelm-en-v2.pt`. Startup fails in `require_pt_checkpoint` because that Docker-only path does not exist in Render's native Python filesystem. The Python service is not ready after that process exits. For the supplied native-service layout, configure `/opt/render/project/src/loelm/checkpoints/loelm-en-v2.pt`; if using the repository Dockerfile, use `/app/checkpoints/loelm-en-v2.pt` instead. This is a confirmed deployment misconfiguration, distinct from a request-time empty generation.

The NumPy warning is non-fatal in that log. The fatal error is the missing checkpoint. The port warning precedes Uvicorn application startup failure; it is not the primary failure shown.

### Empty generation mechanism

The checked-in v2 checkpoint metadata was inspected without loading tensor weights: it declares `max_sequence_length=128`, `vocab_size=259`, and `pad_token_id=256`. The default byte tokenizer uses vocabulary 259 and special IDs PAD 256, BOS 257, EOS 258, so the observed architecture/tokenizer metadata is compatible; no mismatch was found in those fields.

The application prompt builder previously allowed up to 127 input bytes. The backend then sends a BOS-prefixed prompt into the 128-token model context. On a saturated prompt, inference's truncation leaves one generation slot. The supplied chat example included web search; the prompt builder prepends retrieved context, so context can consume the available input budget. The model had an immediate-EOS guard, but decoding also strips whitespace, so a one-token whitespace completion can still become empty text and correctly raise `LOELM_EMPTY_OUTPUT` (HTTP 502 from inference; mapped by the Node backend to 503).

The screenshot confirms Tavily returned five results and the inference service returned `LOELM_EMPTY_OUTPUT`, but not the exact token IDs or exact upstream prompt length. Thus the one-token/whitespace path is a code-supported likely mechanism, not proven for that particular request. The Render startup log separately confirms the current native deployment cannot load its checkpoint until its path is corrected.

## Repairs in this branch

- Keep the 127-byte hard prompt ceiling, but reduce the effective prompt ceiling to 95 bytes for the verified 128-token v2 context, reserving 32 model positions for completion. Newest/current user content remains prioritized; old history and retrieved context are clipped first according to the prompt builder's existing ordering.
- Apply the same 32-token reserve in inference even for callers that bypass the Node prompt builder.
- Prevent EOS for the first up to eight generated tokens. Empty decoded text remains an explicit error; it is never converted into a successful fake answer.
- Log privacy-safe empty-output measurements (token count, EOS position, latency, prompt tokens, generation budget), and pass only numeric diagnostics through the backend to the debug panel.
- If generation fails after successful web retrieval, return normalized search links/descriptions to the UI as source-only fallback material. The UI explicitly says LoeLM did not generate an answer; it does not fabricate or summarize an answer.
- Add `loelm/hard_check.py` to run independent greeting, general-knowledge, writing, and web-evidence prompts against the local checkpoint and report generated token IDs, decoded output, EOS position, elapsed time, and mechanical diagnostics. This script has not been run in this environment.
- Document the Docker and native Render checkpoint paths separately.

## Validation completed here

- `npm test`: **30 passed, 0 failed**.
- `npm run build`: passed.
- `npm run check`: passed.
- `git diff --check`: passed.
- Python syntax compilation for modified LoeLM modules and `hard_check.py`: passed.
- `python -m unittest loelm.test_generation_budget -v`: **5 passed**.
- Prompt-budget reproduction with a 128-token context: truncates a 201-token input to 96 tokens, preserving 32 generation slots.
- Static checkpoint metadata confirms context/vocabulary/pad ID match the default byte tokenizer.

## Not yet validated / deployment gates

- PyTorch, NumPy, FastAPI, and tokenizers are not installed in this workspace; actual checkpoint loading and `loelm.test_model` were not run.
- `AI_MODEL_URL`, `AI_MODEL_API_KEY`, and `LOELM_API_KEY` are not configured here; no authenticated live call was possible.
- The provided Render log shows the inference process exiting because the checkpoint path is wrong. Correct that Render environment value and redeploy before testing requests.
- The four independent generation outputs, web-evidence answer quality, actual HTTP 200 response after repair, model errors, and EOS/token traces have **not** been observed. Run `LOELM_CHECKPOINT_PATH=... python -m loelm.hard_check` in the inference environment, review each output (not just non-emptiness), then run `loelm/live_check.py` with secure service settings and an end-to-end web-search chat check.
- The checkpoint is a research prototype with known coherence limitations. Passing a non-empty-output check cannot establish semantic accuracy. No weights, training data, or production checkpoint were changed.

**Conclusion:** The context-budget issue is addressed in code and the reported Render startup path is identified, but the user's strict production acceptance criteria remain unfulfilled until the native path is corrected, the service is running, and all four live generation cases plus the web-search request are reviewed successfully.
