# LoeLM Next Training Phase — Pipeline Audit and Quality Recovery

**Date:** 2026-12-22  
**Branch:** `codex/loelm-next-training-audit-2026-12-22`  
**Decision:** **BLOCKED — audit findings documented; no new training run, checkpoint write, inference deployment, or production change was performed.**

## Executive summary

The repository's existing safeguards and recent pipeline redesign are materially better than the earlier plain-text training path: role-aware formatting is shared between training and inference, assistant-only targets include EOS, source manifests are validated fail-closed, and checkpoint output guards exist. However, the current evidence does not justify another training run.

The most important blockers are data and reproducibility, not a demonstrated single optimizer defect:

1. The previous broad pretraining corpus, independent validation/test text, and 2,048-entry tokenizer artifacts are not present in the available repository snapshot/history.
2. The regenerated structured SFT inventory previously audited contains only 89 examples (76 train / 13 development), with just eight conversational response turns in train and three in development.
3. The 13 development examples are sourced from documents also used in pretraining and tokenizer fitting. They are not independent validation for a model trained on those materials.
4. The previous pilot audit found Taskmaster dialogue unsuitable for structured SFT and unresolved for pretraining; it must not silently enter a new run.
5. The recent seed-only recovery is deliberately tiny and its seven SFT validation examples contain zero conversation responses. It cannot establish conversational competence.
6. The 100-prompt generation benchmark requested for this phase has not been run against a verified, accessible checkpoint in this repository session. No scores or generated outputs are claimed here.

Therefore no model was trained. This is an intentional fail-closed outcome, not a successful quality-recovery run.

## Scope and inspection evidence

The following tracked files and reports were inspected through the repository's default branch:

- `loelm/model.py`
- `loelm/train.py`
- `loelm/tokenizer.py`
- `loelm/bpe_tokenizer.py`
- `loelm/README.md`
- `loelm/TRAINING_PIPELINE_REDESIGN_V1.md`
- `loelm/LOELM_PILOT_READINESS_V1.md`
- `loelm/LOELM_EXPERIMENTAL_TRAINING_AND_DEPLOYMENT_V1.md`
- `loelm/LOELM_TRAINING_ARTIFACT_RECOVERY_V3.md`
- `loelm/LOELM_AUTONOMOUS_KNOWLEDGE_SYSTEM_V3.md)

This was a tracked-source and report audit. It was not a checkout with an executable Python environment, and GitHub file inspection cannot run the repository's unit tests, calculate fresh hashes for untracked local artifacts, inspect runtime environment variables, or execute inference. Those checks remain explicitly unverified.

## Findings

### 1. Model architecture

`loelm/model.py` defines a randomly initialized, decoder-only Transformer with causal self-attention, pre-normalized residual blocks, GELU feed-forward layers, and learned token/position embeddings. The default configuration is 259 vocabulary IDs, 256-token context, 128-dimensional embeddings, four attention heads, and four layers. Configuration validation checks positive dimensions, head divisibility, dropout range, and PAD ID bounds.

The architecture is a small research model, not a pretrained foundation model. No evidence in the inspected source establishes that capacity is sufficient for broad knowledge, multi-domain instruction following, or long multi-turn conversation.

### 2. Tokenizers

Two tokenizer paths exist:

- `loelm/tokenizer.py`: UTF-8 byte IDs 0–255 plus PAD/BOS/EOS (256–258), giving a 259-ID vocabulary. It is lossless for UTF-8 but token-inefficient.
- `loelm/bpe_tokenizer.py`: local byte-level BPE with byte alphabet coverage and dedicated PAD/BOS/EOS/User/Assistant tokens. It validates a Unicode round trip and stores tokenizer JSON in checkpoint metadata.

The redesign report records a 2,048-entry BPE tokenizer and substantial compression versus byte IDs, but the prior recovery report says that the old 2,048-tokenizer artifact and broad corpus were not recoverable in the available checkout/history. Do not assume that a tokenizer JSON mentioned in a report is currently available or matches a checkpoint. Before training, verify the actual tokenizer file, hash, vocabulary size, special-token IDs, and checkpoint compatibility.

### 3. Training and loss

`loelm/train.py` supports a required rights-eligible data manifest, optional separate validation text, optional BPE tokenizer, deterministic seed, batch/context/model settings, warmup/cosine schedule options, and checkpoint metadata. It rejects empty input and has data-isolation/checkpoint guards. Its fallback 90/10 chronological split is not a substitute for a document/source-held-out split: neighboring passages from the same document can leak across the boundary.

The redesigned SFT path documented in `TRAINING_PIPELINE_REDESIGN_V1.md` uses a canonical User/Assistant formatter, masks user/history positions, supervises assistant response tokens and final EOS, and rejects answers that exceed the response budget instead of silently clipping them. This is the correct direction and should be preserved.

A key caution: the base language-model pretraining objective and assistant-only SFT objective are different. Do not infer that the generic `train.py` loop performs assistant-only loss; verify and use the dedicated SFT path for that behavior. Do not combine changes to architecture, tokenizer, data mix, and optimizer in one untracked experiment.

### 4. Dataset, licensing, provenance, and split quality

The previous pilot readiness report recorded:

- 89 SFT rows: 76 training and 13 development.
- Train composition: 63 QA, 5 explanations, 8 dialogue turns.
- Development composition: 9 QA, 1 explanation, 3 dialogue turns.
- Sources: 53 first-party Basic English Seed rows and 36 Turing Way FAQ rows.
- Every retained row had provenance fields and source hashes matching the then-active manifest.
- Exact normalized prompt overlap and source-group overlap between SFT train/development were zero.
- Nevertheless, development documents were also present in the raw pretraining corpus and BPE fit, so development was not independent of pretraining/tokenizer exposure.

The artifact-recovery report later records a different, seed-only rebuilt experiment from the 2,247-word first-party Basic English Seed. It records 46 SFT training examples (29 QA, 6 explanations, 11 conversation responses) and seven SFT validation examples (all QA; zero conversation responses). The pretraining split was 14 lessons / 4 held-out lessons from that same small seed. This is suitable only as a narrow experimental fixture, not as broad conversational training evidence.

The broad candidate manifest's structural validation is not blanket source approval. Preserve these exclusions and review gates:

- Basic English Extension and proposed lessons: unresolved rights/content review or draft status.
- SQuAD, NQ-Open, CCPE-M: candidate-only pending required rights/owner and human-quality review.
- SGD, MultiWOZ, BYU Chit-Chat, Open Yap 1K, and otoSpeech: excluded under the recorded project constraints.
- Taskmaster: do not use for this pilot; prior review found noisy/incomplete and task-specific assistant turns that can imply actions the model cannot perform. Do not include it in pretraining or tokenizer fitting unless separately reviewed and explicitly authorized.
- Any source with unresolved licensing, missing payload, hash mismatch, missing attribution, or unclear training permission: exclude.

English-only status must be verified at the source/document and record level for any future additions. A source's language label or manifest status alone does not prove that every extracted row is English or high quality.

### 5. Generation and repetition diagnosis

The observed output pattern ("The the the so the...") is consistent with a model that has not learned robust conditional language generation. Plausible contributors supported by the project history include:

- Very small or narrow training material relative to the breadth of prompts.
- Insufficient conversational assistant targets, with QA and project-specific FAQ material dominating the SFT rows.
- Small model capacity and undertraining for the number of tasks expected.
- Byte-token inefficiency in the 259-ID tokenizer path.
- Greedy decoding/repetition loops noted in earlier benchmark history.
- Possible tokenizer/checkpoint/config mismatch if the loaded tokenizer is not the one bundled with the checkpoint.
- Inference prompt formatting, stopping/EOS handling, and decoding settings must be checked end-to-end, even though the redesign introduced a shared formatter.

These are hypotheses to test, not a root cause proven by this audit. No new generation was run in this session. Repetition penalties or sampling changes can reduce visible loops but cannot replace adequate data, correct checkpoint/tokenizer pairing, or training quality.

### 6. Knowledge store and retrieval

The knowledge-system V3 report explicitly says the full acceptance criteria are not met. Database credentials/provider identity were absent, so migrations and live database integration were not run. Tavily was retrieval-only and not live-tested; automatic results were not persisted. Autonomous approval, conflict resolution, scheduled refresh/retry, rights-safe dataset export, and training were not implemented/validated.

Keep retrieval separate from model-weight training. Do not automatically place retrieved web text or approved knowledge records into training data. Future export must require explicit training eligibility, rights/policy evidence, English validation, provenance, content hashes, sensitive-data screening, quality review, deduplication, and held-out exclusion.

## Protected checkpoint status

The prior experimental-training report records these hashes:

- Production `loelm/checkpoints/loelm-en-v2.pt`: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- Existing experimental candidate (as recorded in that report): `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`

The seed-recovery report separately records an experimental recovery-v3 checkpoint hash `5385a5229ce324a54317cb18a16c4b0b7b16861ed85b561c09ccaef959fab05e` and tokenizer hash `ca56d63c1b145405db4bd4ee1f3fcd050601bd902119e4c29f0d5b727153b5db`.

These are historical report values, not freshly re-hashed files in this session. No checkpoint file was written, updated, moved, deleted, promoted, or deployed by this audit. Production `loelm-en-v2.pt` was not targeted.

## Evaluation plan — required before any future training

A reproducible benchmark must contain at least 100 fixed prompts, with separate categories and a sealed evaluation split:

| Category | Minimum | Required measurements |
|---|---:|---|
| General conversation | 30 | Completion, coherence, relevance, repetition |
| Knowledge | 20 | Factual correctness, abstention when uncertain |
| Instruction following | 20 | Constraint adherence, format adherence, completion |
| Reasoning | 20 | Correctness, intermediate consistency, unsupported claims |
| Multi-turn conversation | 10 | Context retention, turn consistency, response completion |

For each model, store raw prompts, raw generations, checkpoint/tokenizer hashes, decoding parameters, seed, runtime/device, and evaluator version. Use the same prompts and decoding settings for baseline and candidate. Human scoring should be blind to model identity where possible. Report per-category scores, aggregate scores, completion rate, repeated n-gram/loop rate, EOS/stop behavior, and examples of failures. Do not use the evaluation prompts for training, tokenizer fitting, prompt tuning, or retrieval-index construction.

No benchmark results are included because no checkpoint inference or human scoring was executed in this session. A test plan is not a test result.

## Required next steps before training

1. Obtain a real working checkout/runtime and inventory the exact files under `loelm/`, including ignored local artifacts, without modifying them.
2. Re-hash protected checkpoints and record the results before any experiment.
3. Recover or rebuild a source-filtered dataset from individually verified payloads. Exclude Taskmaster from both pretraining and tokenizer fitting for this pilot.
4. Build document/source-level train, validation, and sealed test partitions **before** tokenizer fitting. Validation and test documents must not appear in pretraining or tokenizer data.
5. Add enough reviewed, permitted, natural English dialogue and instruction-response material to support the intended claims. Do not inflate counts by duplicating or synthetically paraphrasing examples.
6. Verify tokenizer/checkpoint pairing and run round-trip, special-token, role-boundary, EOS, and context-budget tests.
7. Run the complete 100-prompt benchmark on the existing baseline first. Save raw generations and human ratings.
8. Only if the data gate passes, run one isolated candidate experiment with a unique output path and immutable manifest/config hashes. Change one major variable at a time.
9. Compare candidate and baseline on the same sealed benchmark. Stop if repetition, completion, or held-out quality regresses.
10. Keep experimental checkpoints out of inference defaults and do not deploy or merge without a separate explicit approval.

## Test and training execution record

- Source/report inspection: completed for the files listed above.
- Python unit tests: **not run** (no repository runtime exposed in this session).
- Dataset re-hashing and full manifest/payload validation: **not run**.
- Baseline inference and 100-prompt evaluation: **not run**.
- New training: **not run**; blocked by dataset/validation readiness and inability to verify local ignored artifacts.
- New checkpoint SHA-256: **not applicable**.
- Deployment: **not performed**.

## Final suitability decision

**Not suitable for another broad conversational training run yet.** The pipeline contains useful safeguards and a better SFT design, but the available training evidence is too small, too narrow, and not independently held out. The immediate priority is a verifiable source-level dataset and a baseline evaluation—not more optimizer steps.