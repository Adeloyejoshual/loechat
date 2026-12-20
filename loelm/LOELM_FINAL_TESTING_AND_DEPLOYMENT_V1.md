# LoeLM / LoeChat — Final Testing and Deployment v1

**Production recommendation: NO-GO.** A private, isolated LoeChat experimental staging preview is running and routes chat prompts through the actual inference API to the exact requested checkpoint. Model loading and API integration pass. Actual outputs are malformed/incoherent, so this is a hands-on negative-control/testing preview—not a usable assistant, public release, or production deployment.

## 1. Implemented

- Verified and loaded the requested checkpoint at `loelm/experimental_runs/recovery-v3/loelm-seed-recovery-v3.pt`.
- Added an explicit, fail-closed inference opt-in for experimental staging only. Experimental checkpoint serving requires `LOELM_ALLOW_EXPERIMENTAL_STAGING=1`, an experiment label containing `STAGING`, and the exact expected checkpoint SHA-256. Normal inference still rejects `experimental_only=true` checkpoints.
- Inference checks checkpoint digest at startup and model/tokenizer vocabulary compatibility. `/health` and `/ready` report the selected digest and configuration.
- Loaded the checkpoint's embedded BPE tokenizer and verified it tokenizes identically to the saved tokenizer file on role-formatted and Unicode samples.
- Added a staging-only same-origin API bridge at `/api/staging`. It returns the model's unaltered text, marks it `source: model-generated`, exposes repetition-check status, and does not call built-in replies or write to PostgreSQL.
- Added bounded staging request lengths, fixed generation budget, per-client rate limit, and a two-request in-flight limit. Staging CORS is disabled; same-origin LoeChat requests work.
- Updated the React interface for an explicit **PRIVATE MODEL STAGING** label; system notices have a separate role and label, model answers are labeled `LoeLM · model-generated`, and each shows the generated token count. Raw model text is not replaced with canned answers. Errors remain errors, not fabricated replies.
- Added an ephemeral local browser-session test flow: multi-turn history is sent to the model; “New chat” clears the session. Messages are not persisted and no PostgreSQL is required for this test-only mode. Production account/login/database code is unchanged.
- The UI uses the existing canonical `User: …\nAssistant:` conversation format and relative `/api` calls. Browser code never receives the model API key or calls localhost.
- Existing baseline API on port 8123 remains running. New model API is on port 8124; LoeChat staging application is on port 3000.

## 2. Model, tokenizer, and integrity

| Artifact | Path | SHA-256 / settings |
|---|---|---|
| Experimental checkpoint | `loelm/experimental_runs/recovery-v3/loelm-seed-recovery-v3.pt` | `5385a5229ce324a54317cb18a16c4b0b7b16861ed85b561c09ccaef959fab05e` |
| Saved BPE tokenizer | `loelm/training_artifacts/recovery-v3/tokenizer-512.json` | `ca56d63c1b145405db4bd4ee1f3fcd050601bd902119e4c29f0d5b727153b5db` |
| Protected v2 checkpoint | `loelm/checkpoints/loelm-en-v2.pt` | `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d` (unchanged) |
| Protected first checkpoint | `loelm/checkpoints/loelm-en-first.pt` | `ba039bc64713a9b96a9afd3ed3217c5ec05bf254aee0a04bb16d0b080d5e0dff` (unchanged) |

**Tokenizer SHA-256:** `ca56d63c1b145405db4bd4ee1f3fcd050601bd902119e4c29f0d5b727153b5db`.

Checkpoint model config: vocabulary 512, max context 128, embedding dimension 64, 4 attention heads, 2 transformer layers, dropout 0.1, pad ID 0. Tokenizer IDs: PAD 0, BOS 1, EOS 2, `User:` 3, `Assistant:` 4. The exact requested checkpoint digest is enforced by the experimental staging process.

The API model/tokenizer round-trip and compatibility checks passed. Inference applies the same canonical role wrapper and tokenizer used by the training code. Important limitation: this candidate's actual training run was plain-text causal pretraining; it did **not** optimize on role-formatted chat turns. The role format/tokenizer are structurally compatible, but the model has little or no learned assistant-turn behavior.

## 3. Live staging URL and deployment configuration

**Open the live preview titled “LoeChat Experimental Staging App” (port 3000).** Arena preview URL:

`https://3000-iebrh7q6n4td5j22kexpp.e2b.app`

Inference service URL within the sandbox: `http://127.0.0.1:8124` (server-to-server only). Baseline remains at `http://127.0.0.1:8123`. The browser talks only to same-origin `/api/staging/*`; the Node server proxies to inference with the API key in process environment.

Active process environment (secret values intentionally omitted):

```text
PORT=3000
LOECHAT_STAGING_MODE=1
AI_MODEL_URL=http://127.0.0.1:8124
AI_MODEL_API_KEY=<ephemeral, server-side only>
AI_MODEL_MAX_NEW_TOKENS=48
AI_MODEL_TEMPERATURE=0.2
AI_MODEL_TOP_K=16

LOELM_CHECKPOINT_PATH=<absolute path to requested experimental checkpoint>
LOELM_EXPECTED_CHECKPOINT_SHA256=5385a5229ce324a54317cb18a16c4b0b7b16861ed85b561c09ccaef959fab05e
LOELM_ALLOW_EXPERIMENTAL_STAGING=1
LOELM_EXPERIMENT_LABEL=EXPERIMENTAL STAGING — seed-recovery-v3
LOELM_TORCH_THREADS=2
```

The web UI build was created with `VITE_LOECHAT_STAGING_MODE=true`. The model API key is in process environment and an ephemeral `/tmp` key file only; it is not embedded in frontend assets, report, source, or Git. Staging route is only mounted when `LOECHAT_STAGING_MODE=1`. API key requests without the correct header are rejected by inference.

Health/readiness:

- App bridge: `GET /api/staging/health` — returns app readiness and proxied model digest/config.
- Model: `GET /health` and `GET /ready` on port 8124.
- Verified output reports checkpoint digest `5385a522…fab05e`, vocab 512, context 128, ready status.

The app preview is sandbox staging, not a separately hosted production-like cloud environment. Do not distribute this experimental preview as a public launch.

## 4. Test results

### Loading, API, and security checks

- PyTorch loads the exact checkpoint; strict model construction succeeds. Bundled tokenizer loads and has the same vocabulary size and tokenization as `tokenizer-512.json` on `User: Hello!\nAssistant:`, a math prompt, and Unicode.
- Checkpoint digest check and experimental-only gate: pass. Without the explicit staging gate, the experimental checkpoint remains rejected. Inference guard was directly tested and rejected the candidate when serving was not opted in.
- `/health`, `/ready`, app `/api/staging/health`, and app `/` returned 200; health identified the requested checkpoint hash.
- Inference request without model API key: **401**. `max_new_tokens=201`: **422**. Empty app message: **400**. 1,201-character app message: **413**.
- Concurrent app requests: two generation requests completed (200); a third concurrent request returned **429 STAGING_BUSY**. The server enforces at most two in-flight generations and 12 requests/minute/client.
- Cross-origin probe returned no `Access-Control-Allow-Origin`; same-origin app requests worked.
- `npm run build`: passed. `npm audit --omit=dev`: **0 vulnerabilities**. `node --check server.js` and `node --check backend/routes/staging.js`: passed.
- No database was touched by the staging model chat route. The persistent LoeChat routes still require PostgreSQL, as expected from `backend/config/database.js`.

### Actual model-generated outputs through the LoeChat staging API

These were returned by `POST /api/staging/generate` with `source=model-generated`, not templates. Temperature 0.2, top-k 16, cap 48 tokens; observed latency was about 0.08–0.11 seconds per request on this sandbox CPU.

- `Hello!` → `".s \n\n\nuu a\n\nu.\n\n\n\n\n\n\n\n\n\n to.\n.\n\n\n\n\n\n\ns\n\n you. the\ning..."` (48 generated tokens; repetition heuristic did not flag it, which demonstrates that the heuristic is not a semantic quality check).
- `What is 2 plus 2?` → `".\n..\n?\n?\n\n\n\n\n.\nu\n? you..u\ny at\n the.s\n o\n.\n\n the..o a\n."` (48 tokens; malformed/non-answer).
- `I am practicing English. What should I try next?` → `"a\n.\n. a..\n\n a a...\nI\n.\n\n..?\n. a.\n?u..\n.\n\n..I\n\n aing\n\n\n?"` (48 tokens; repetition screen flagged dominant-token output).

A multi-turn request sequence (greeting, math question, English follow-up) was sent with previous user/assistant turns in the history payload. Outputs remained malformed; no useful context retention was demonstrated. In all 48-token samples the model reached the generation cap; **EOS was not observed before the cap**, so practical EOS stopping was not demonstrated. The implementation passes EOS ID to `model.generate`; user testing should still treat the cap as the effective stop condition.

### Failure modes and breadth

- Greetings/everyday chat: fail (malformed fragments).
- Arithmetic and general knowledge: fail (no answer).
- Multi-turn context: no demonstrated retention.
- Repetition/malformed output: severe; smoke detector sometimes misses punctuation/fragment gibberish.
- Empty/whitespace-only decode observed before the empty-response guard was added; current inference returns an error for truly empty decoded output. The later short EOS-cap check returned a single period, still malformed.
- Model service has no memory feature. Browser test state keeps up to six turns in React memory and starts over on New chat/refresh; it is not saved.
- Model process RSS was approximately 586 MB (PyTorch/runtime overhead dominates); backend Node about 73 MB. Generation latencies above are single-sandbox observations, not service-level guarantees.

### Frontend, authentication, and device testing

- The app is built in explicit staging mode; staging banner, generated-source label, generated token count, loading indicator, error feedback, composer, conversation history handoff, and New chat reset are implemented.
- Frontend-to-Node-to-model HTTP path is wired and the same-origin endpoint was exercised with real model requests. The frontend was built and served successfully.
- This environment has no installed browser automation binary, so I could not click through the UI or make a physical phone/desktop viewport test. The live preview is available for you to test. Responsive CSS includes a <=700px mobile layout, but visual/device acceptance is pending your own browser/phone review.
- Staging mode intentionally bypasses account auth and persistent conversation routes so it works without PostgreSQL; it is ephemeral and uses the sandbox preview. Thus actual signup/login, saved history, cross-session conversation reopening, and production authentication were **not** tested. The production-mode app routes still require a provisioned PostgreSQL service and `DATABASE_URL`.

## 5. Deployment, security, and recovery notes

- Current deployment is three sandbox processes: app `3000`, experimental model `8124`, prior baseline `8123`. App/API bind `0.0.0.0` for the Arena preview proxy. The baseline model selection is untouched.
- Staging generation caps: frontend bridge 1,200 characters/message, history last six turns (500 chars each), prompt about 3,000 chars, 48 new tokens, 12 requests/minute/client, max two concurrent requests. Direct inference is API-key protected and caps max new tokens at 200; normal LoeChat staging uses 48.
- No secrets are in committed frontend assets or report. The model key exists only in environment and ephemeral local `/tmp` storage. Never use real customer/private content in this test mode.
- For rollback: stop the `LoeChat Experimental Staging App` and `LoeLM Experimental Model Staging` processes. Baseline port 8123 remains available. The experimental checkpoint is not promoted or selected by default. For recovery, rerun with the exact hash gate and keep checkpoint/tokenizer pair together.
- This report does not claim authentication hardening, persistent chat, external hosting, independent security penetration testing, or real-device acceptance.

## 6. Remaining blockers and recommendation

1. **Model quality is the decisive blocker:** raw generation is incoherent and often nonsensical. Do not launch publicly or present this as a useful assistant.
2. **Staging-only app has no user login or persisted history:** the actual application requires PostgreSQL for those functions. Provision a private staging database only when testing account/session and persisted-conversation flows; that database is not needed for model inference/training.
3. **Independent evaluation is absent:** no blind human ratings or separate conversational test were run. Loss from four held-out lessons is not evidence of conversation quality.
4. **Browser/phone validation remains with the user:** preview is live, but no browser automation/physical devices were available here.
5. **EOS stop behavior not seen in sampled generations:** all useful API tests reached the 48-token budget without EOS.

**Final decision: NO-GO for production/public release. GO only for private, clearly labeled, non-sensitive experimental testing of the actual model pipeline.** The staging preview is open and the exact model is connected, but expect poor outputs; do not expose it to customers or treat it as production-ready.
