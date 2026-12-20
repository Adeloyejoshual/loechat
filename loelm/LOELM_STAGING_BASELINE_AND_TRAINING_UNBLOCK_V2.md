# LoeLM Staging Baseline and Training Unblock v2

**Status:** Baseline API is running in an isolated staging process on port `8123` using the protected v2 checkpoint. The checkpoint loads with the current service and matching byte tokenizer. Actual API generations were tested and expose severe repetitive degeneration. The full LoeChat browser flow could not be tested because the repository app requires a configured PostgreSQL `DATABASE_URL` and no database configuration is present; no UI response is being passed off as model output.

No training was started. The former candidate training manifest is structurally valid, but its exact corpus, validation corpus, and redesigned tokenizer are absent. Some other sizeable SFT artifacts are present, but their own manifest explicitly marks them candidate-only pending owner-rights and human-quality review. Those files are not treated as admitted pretraining data. No protected checkpoint or source hash was changed.

## Phase A — Baseline staging

### Compatibility inspection

Checkpoint: `loelm/checkpoints/loelm-en-v2.pt`

- SHA-256: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- `torch.load(..., map_location="cpu", weights_only=True)` succeeds.
- Metadata: model type `LoeLM`; config `vocab_size=259`, `max_sequence_length=128`, `embedding_dimension=64`, `attention_heads=4`, `transformer_layers=2`, `dropout=0.1`, `bias=true`, `pad_token_id=256`; training steps `5000`; seed `42`.
- `LoeLM.from_checkpoint(..., map_location="cpu")` succeeds with strict model-state loading.
- Checkpoint has no bundled tokenizer configuration. Current `tokenizer_from_checkpoint` falls back to byte v1: vocabulary 259, PAD 256, BOS 257, EOS 258. This matches model vocab and current inference code. Therefore **compatible; no checkpoint conversion or modification was needed**.
- The checkpoint metadata does not set `experimental_only=true`; the existing inference guard permits this explicit v2 selection. That is a service-load fact, not a production-quality approval.

### Isolated API process

- Command: `LOELM_CHECKPOINT_PATH="$PWD/loelm/checkpoints/loelm-en-v2.pt" LOELM_API_KEY="<ephemeral key read from /tmp/loelm_staging_api_key>" LOELM_TORCH_THREADS=2 LOELM_EXPERIMENT_LABEL='BASELINE EXPERIMENT — loelm-en-v2.pt' .venv/bin/uvicorn loelm.inference:app --host 0.0.0.0 --port 8123`
- Live staging endpoint: `/health` and authenticated `POST /generate` on port 8123.
- API credential was generated ephemerally outside the repository; it is not recorded here. The API continues to require `X-LoeLM-API-Key`.
- `loelm/inference.py` now returns an `experiment_label` field in health and generation responses. This is a label only; production defaults and checkpoint selection were not changed.
- The new process is the isolated live preview **LoeLM Baseline Staging API**. No production service was redirected to it.

### Actual API checks

Commands used locally:

```sh
curl -sS http://127.0.0.1:8123/health
curl -sS -o /tmp/noauth.json -w '%{http_code}\n' \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"Hello there!","max_new_tokens":12,"temperature":0}' \
  http://127.0.0.1:8123/generate
# Authenticated generation used the ephemeral key from /tmp/loelm_staging_api_key.
```

Observed results:

- Health: `200`, `success=true`, checkpoint `loelm-en-v2.pt`, `status=ready`, label `BASELINE EXPERIMENT — loelm-en-v2.pt`.
- Missing API key: `401`, `{"detail":"Invalid model service credentials."}`.
- Authenticated actual generation (greedy / `temperature=0`):
  - Prompt `Hello there!` → `and and the the the the the sof the the` (40 tokens).
  - Prompt `What is 2 plus 2?` → `and and and and and and the the the se` (40 tokens).
  - Prompt `I like music. What about you?` → `and the the the the the the the so the` (40 tokens).
- These are real API-generated text, not templates. Results show repetition/collapse and failure to answer; this baseline is useful for plumbing/negative-control testing only, not user-facing service.
- Post-test checkpoint SHA-256 remains `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`.

### LoeChat interface check — blocked, not simulated

The existing React app sends chat through authenticated LoeChat backend endpoints (`/api/ai/conversations/:id`) and persists conversations through PostgreSQL. `server.js` exposes those routes, and `backend/config/database.js` requires `DATABASE_URL`. This checkout has no `.env`/database URL configured. Running the frontend alone would only show the hardcoded welcome screen and would not send a real model prompt. The existing backend also requires a LoeChat account/conversation before chat submission.

Therefore no message was sent through the browser interface, and the welcome text was not described as a generated answer. The baseline is API-tested but not full-interface-tested. Short path to complete UI testing: provision a disposable staging PostgreSQL database, configure its URL for the backend, point `AI_MODEL_URL` and `AI_MODEL_API_KEY` at this staging API, start the existing backend/frontend, then sign up with a test account and submit the same prompts. Do not commit staging credentials.

## Phase B — Training source and artifact audit

### Active manifest and eligibility interpretation

- `loelm/data_sources_en_candidate.csv` SHA-256: `f4c278cc083bb8e40a5d594f91d95bf2cfe59ac82964042a0b08d4d930f68f01`.
- Command `.venv/bin/python loelm/validate_english_manifest.py --manifest loelm/data_sources_en_candidate.csv` passes with 21 English document records across 17 sources. The validator explicitly says this checks declarations/record completeness; it is not independent legal review.
- The 21 manifest records marked approved and potentially eligible by their recorded permissions are: Basic English Seed; 18F accessibility, content guide, methods and UX guide; Carpentries instructor training; Data Carpentry Python ecology, R social science and SQL ecology; GSA plainlanguage general-English and history slices; Library Carpentry overview; Software Carpentry Git novice, Python Gapminder, Python inflammation and Shell novice; and The Turing Way history, FAQ and science slices. Use only with the records' stated conditions, including CC-BY attribution and the seed's exact-file permission. This is the **manifest-eligible source set**, not a statement that their missing aggregate input is ready to train.
- Google Taskmaster-1/2/4 has two approved manifest records (natural dialogue and QA), but it is excluded from this run's usable set because the prior source-quality/readiness audit specifically requires its removal from the pilot corpus and tokenizer fit. Its presence in the broad active manifest means that manifest cannot be handed unchanged to a run intended to exclude it.
- No active-manifest records identify SGD, BYU Chit-Chat, MultiWOZ, Open Yap 1K, or otoSpeech. These remain excluded/quarantined by the explicit instruction; their local acquisitions are not used for training.

### Excluded, quarantined, or not presently eligible

- **Taskmaster:** excluded for this experimental run pending the explicit quality concern in `LOELM_PILOT_READINESS_V1.md`; not a conclusion that its license is invalid.
- **SGD:** explicitly excluded by user instruction; unresolved share-alike/rights conditions remain. Local ZIP/extraction presence is not admission.
- **BYU Chit-Chat, MultiWOZ, Open Yap 1K, otoSpeech:** explicit user exclusions; no use or promotion.
- **SQuAD v1.1 and NQ-Open:** present in `external_acquisition_v1` SFT artifacts with CC BY-SA records, but `structured/manifest.json` labels the acquisition `candidate_only_owner_rights_and_human_quality_review_required`. Not admitted for the requested training run absent those reviews; no training use here.
- **CCPE-M:** dataset manifest records CC BY 4.0 and attribution, but same candidate-only owner-rights and human-quality review gate applies. Its 116-conversation tokenizer-fit artifact is not evidence that source admission is complete.
- **Basic English Extension / proposed lessons:** unresolved permission/rights or draft-content status; excluded.
- Other pending leads (including OpenAssistant, SENSUS, QASC, Lin Says and classics items where applicable) are not part of the active approved source set and remain pending; no payload was promoted.

### Missing artifacts and blocker separation

The redesigned wrapper `loelm/train_redesigned_experimental.py` pins a particular set of exact hashes and requires:

- `loelm/data/candidate_training.txt` (expected SHA-256 `a09994c4f76bcf28fc2c4d9e20d88c419d1729a203ee1e5a21ff228827b46c56`) — **missing**.
- `loelm/data/candidate_validation.txt` (expected SHA-256 `f54152a2b5be9fc1824b4a57b998ab0de11c6436bd8c85510b74b0cf8944130f`) — **missing**.
- `loelm/experimental_runs/pipeline-redesign-v1/tokenizer-2048.json` — **missing**.
- The corresponding redesigned run directory / metrics — **missing**.
- Candidate payloads for the 21 manifest records in `loelm/data/candidate_documents/` — no such directory/artifacts were present in the checked workspace. Source downloads/extracted content for the modern candidate are likewise absent.
- A Taskmaster-free pilot-specific manifest and exact corpus/tokenizer hashes — **missing**. Current wrapper will not accept a newly filtered corpus without an intentional reviewed update to its pinned hashes/inputs.

There are present artifacts at `loelm/data/external_acquisition_v1/structured/train.jsonl` (SHA-256 `9cfb59d3c45dcdcd6058ca7255416e0091fce0ad441284711fb19a934f7e259f`, 264,521,138 bytes) and `development.jsonl` (24,102,030 bytes), with a 2,048-vocabulary tokenizer (`490f6488b51750f5b0b0af0be25be961f4994746887a3b7fd01ed16add10436c`). Their own manifest reports 170,784 train examples and 13,381 development examples, but records `admission_status=candidate_only_owner_rights_and_human_quality_review_required`; they cannot presently clear the source-eligibility gate. The dev source families (SQuAD and NQ-Open) are excluded from tokenizer fit per its manifest, but there are 13 development prompt overlaps removed, and this artifact does not satisfy the redesigned wrapper's exact candidate corpus/tokenizer requirements.

The older `candidate_training_authorization.json` names a different text corpus and validation set and hashes matching the redesigned wrapper, but the actual files are absent. It also specifies a byte-tokenizer v2 warm start, which is not compatible with the redesigned BPE pipeline's no-warm-start requirement. That historical authorization/result is not a substitute for present files or a new run.

### Can the previously admitted corpus support limited training?

**Permission basis: provisionally yes for the approved, permitted records in the active modern manifest, subject to the recorded attribution/permission conditions and normal source-level review.** The corpus named by the prior authorization is not available locally at its recorded hashes, and the redesigned wrapper's broad pinned candidate includes Taskmaster, which this experiment must omit. Therefore **the previously authorized aggregate cannot be run as-is**. This is an artifact/pipeline eligibility blocker, not proof that every source permission is missing.

**Separate SFT-acquisition corpora: no, not yet.** Their manifest says candidate-only and requires owner-rights and human-quality review. Independent evaluation is a third, distinct issue: the presence of nominal development examples does not complete human quality/rights admission, nor justify broad capability claims. Do not say evaluation is the only remaining blocker.

### Shortest practical path to next training run

The single most important immediate requirement is **a hash-pinned, Taskmaster-free pilot corpus plus its matching disjoint validation and tokenizer artifacts, rebuilt from the already-approved local source payloads**. The source payloads are currently missing. Restore/acquire only the active manifest's eligible source payloads at their pinned revisions, verify each content hash and attribution, omit Taskmaster and all other excluded/pending records, make document-level validation/test splits before tokenizer fitting, and generate a fresh BPE tokenizer on training-only text. Then update the redesigned wrapper's explicit hash allowlist to those reviewed artifacts and run its fail-closed checks. Do not use the candidate-only CCPE/SQuAD/NQ set unless the separately recorded owner-rights and human-quality reviews are completed. Keep independent human generation evaluation as a required post-training gate; do not imply the validation corpus alone proves conversational competence.

## Phase C — Preservation, commands, and limits

Commands/checks completed:

```sh
.venv/bin/pip install -r loelm/requirements.txt fastapi uvicorn
.venv/bin/python - <<'PY'  # torch checkpoint metadata, strict model load, tokenizer restore
...
PY
.venv/bin/python loelm/validate_english_manifest.py --manifest loelm/data_sources_en_candidate.csv
.venv/bin/uvicorn loelm.inference:app --host 0.0.0.0 --port 8123
```

The first system `python -m pip` attempt failed under PEP 668; installation then succeeded in repository `.venv`. PyTorch selected from the available package index was 2.16.0; it emitted a non-fatal warning that NumPy is absent. Generation still succeeded on CPU. The checkpoint-guard, model, and byte-tokenizer unit tests passed: `cd loelm && ../.venv/bin/python -m unittest test_checkpoint_guard test_model test_tokenizer -v` (19 tests, all OK). An initial module-style invocation from the repository root failed to import top-level test dependencies; rerunning from `loelm/` with the documented discovery context succeeded. No full browser/backend test was possible without `DATABASE_URL`.

Protected checkpoint hashes checked:

- `loelm/checkpoints/loelm-en-v2.pt`: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d` (unchanged).
- `loelm/checkpoints/loelm-en-first.pt`: `ba039bc64713a9b96a9afd3ed3217c5ec05bf254aee0a04bb16d0b080d5e0dff` (unchanged).

No experimental checkpoint was prepared, no model was promoted, no English-only target scope was changed, and no source evidence/hash was edited. The only code change is the staging experiment label returned by the existing LoeLM inference API. Baseline staging is an isolated plumbing experiment; its repetitive output is a clear failure signal and does not indicate deployment readiness.
