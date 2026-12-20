# LoeLM Training Artifact Recovery and Rebuild v3

**Outcome:** Repository/Git-history inspection recovered one usable, exact-hash approved source file—the first-party Basic English Seed. The previous 674,321-word aggregate corpus, pretraining validation/test files, and redesigned 2,048-tokenizer artifacts were not recoverable in this checkout or its available Git history. Rather than invent or substitute text, I rebuilt a small, reproducible, lesson-held-out research corpus from the admitted Seed only, trained a matching BPE tokenizer, validated the artifacts, and completed one small isolated CPU pretraining run. The result is a **tiny experimental artifact**, not a broad model-quality or conversational evaluation.

No PostgreSQL was needed. Protected checkpoints were not modified, and the earlier baseline staging API was left running.

## 1. Recovery search and findings

### Search performed

- Searched the complete `loelm/` tree for text/JSONL/JSON/CSV/checkpoint and pipeline artifacts, including paths under ignored `loelm/data/` and `loelm/experimental_runs/`.
- Examined active source manifests and provenance/rights records, source-acquisition directories, tokenizer fit artifacts, preprocessing/build scripts, quarantine folders, and prior corpus/run reports.
- Checked Git-tracked paths for the missing candidate corpora and redesign tokenizer and searched all available commit history for them. `git rev-list --all --count` reports only **one available commit** (a grafted/shallow checkout); the expected generated files are not tracked in that commit. Thus Git history available here cannot restore the old ignored artifacts.

### Recovered, usable source

| Original file | Why it is eligible | Integrity |
|---|---|---|
| `loelm/corpora/basic_english_seed.txt` | Exact-file first-party project permission and attribution record in `loelm/corpora/BASIC_ENGLISH_SEED_RIGHTS.md`; the active candidate manifest has its record as `approved`, `permission-granted`, attribution required. This is permission for this exact file and LoeLM project training, not an open license or permission for other files. | 12,017 bytes; 2,247 whitespace words; SHA-256 `3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af` (matches rights record and active manifest). Rights-record SHA-256: `d7cd644e8fae561708a0b93f6f304da9f43a71ee3f5d51ba31638057dbd667cd`. |

### Found but not admitted for this run

- `loelm/corpora/basic_english_extension.txt` and `loelm/corpora/basic_english_proposed_lessons_review.txt`: rights/content review is unresolved or draft; excluded.
- `loelm/data/external_acquisition_v1/raw/{ccpe,squad,nq_open}/...`, `structured/train.jsonl`, `structured/development.jsonl`, and `tokenizer/{ccpe_fit.txt,ccpe-tokenizer.json}` exist. The acquisition record marks the structured set **candidate-only pending owner-rights and human-quality review**. Not used.
- `loelm/data/conversational_acquisition_v2/` includes SGD and MultiWOZ archives/extractions and a staged corpus. These are excluded; user constraints remain in force.
- `loelm/data/conversational_acquisition_v3/quarantine/chitchat/` contains BYU Chit-Chat-derived material. It remains quarantined and unused. Open Yap 1K and otoSpeech remain excluded; no artifacts were promoted.
- The active broad manifest `loelm/data_sources_en_candidate.csv` is 21 records / 17 sources and passes structural validation, but the source payload directory and aggregate artifacts that the old wrapper expected are missing. It also contains Taskmaster records; those cannot be carried into this seed-only rebuild.

### Previously generated but unrecoverable artifacts

The prior records in `loelm/CANDIDATE_CORPUS_BUILD.md`, `loelm/candidate_training_authorization.json`, and `loelm/TRAINING_PIPELINE_REDESIGN_V1.md` cite these paths/hashes, but the files are absent from the repository tree and not present in available Git history:

- `loelm/data/candidate_training.txt` — last recorded SHA-256 `a09994c4f76bcf28fc2c4d9e20d88c419d1729a203ee1e5a21ff228827b46c56`.
- `loelm/data/candidate_validation.txt` — last recorded SHA-256 `f54152a2b5be9fc1824b4a57b998ab0de11c6436bd8c85510b74b0cf8944130f`.
- `loelm/data/candidate_test.txt` — old report records SHA-256 `60c71a8f80740a3671471ae4d6daabba7be756816b504bb4f63514474577f48c`.
- `loelm/data/candidate_documents/` and `loelm/data/candidate_build_report.json`.
- `loelm/data/pipeline_redesign_v1/` including `approved_source_documents.jsonl` and former SFT split/audit outputs.
- `loelm/experimental_runs/pipeline-redesign-v1/tokenizer-2048.json` (the old redesign report records BPE SHA-256 `7f9e74a41fe371a3253e1c8514cfdc7b09093d74368afccf485ab5c313ba3a37`) and the associated run artifacts.
- Old modern source payload tree `loelm/data/modern_sources/` and the generated `loelm/data/modern/pretrain_train.txt`, `pretrain_val.txt`, `pretrain_test.txt`.

The active manifest itself is present and unchanged during this task: SHA-256 `f4c278cc083bb8e40a5d594f91d95bf2cfe59ac82964042a0b08d4d930f68f01`. Its old exact aggregate cannot be reconstructed from the one-file Seed alone; instead this report records a new versioned dataset whose source scope is explicit and verifiable.

## 2. Rebuilt artifacts

All rebuild outputs are in the permanent, versioned path `loelm/training_artifacts/recovery-v3/` (not in ignored `loelm/data/`). Rebuild code is `loelm/rebuild_seed_experiment_v3.py`.

- Source manifest subset: `loelm/training_artifacts/recovery-v3/source_manifest.csv` — exactly the active Seed row copied without changing its evidence; SHA-256 `d586d55c6a6c60c735c0b93f6572c0d23070fc53daa2f6816b4744966326837d`.
- Pretraining train text: `pretrain_train.txt` — 14 of 18 complete lessons; 1,713 words, 9,163 bytes; SHA-256 `079428231c32e81b800baa2d8cbed77022e6890699293bd6cfaff714457592f2`.
- Pretraining validation text: `pretrain_validation.txt` — 4 held-out complete lessons; 534 words, 2,854 bytes; SHA-256 `d678735a7c93f1b05b1fb932acc4725bf1b9832d2bc0b7d1dc3d10ef45b18a79`.
- Structured assistant SFT train examples: `sft_train.jsonl` — 46 rows: 29 QA, 6 explanations, 11 conversation responses; SHA-256 `79d85daf3359c813f4346befd7546fdc7ac163b35a109a7e3b05b927ba75a854`.
- Structured assistant SFT validation examples: `sft_validation.jsonl` — 7 QA rows and **zero conversation responses**; SHA-256 `199a09d5582c7f8555315dedd32bdcb35346778fa426e2e9dc10fd9428c33953`.
- Role-aware byte-level BPE tokenizer: `tokenizer-512.json`; 512 IDs, SHA-256 `ca56d63c1b145405db4bd4ee1f3fcd050601bd902119e4c29f0d5b727153b5db`.
- Explicit tokenizer record: `tokenizer_config.json`; SHA-256 `72c9acbe0f612c655303577a97c7834e81bff5d296c6557d780465ca7bb756cc`.
- Build and provenance inventory: `build_metadata.json`; SHA-256 `442e959ed123f5e0dc857716c893c81838b11fa47aaa0a17e75fb69bd884db83`.
- Training/run ledger: `run_manifest.json` (checkpoint and metrics ledger).

Training sources in this run: **Basic English Seed only**. No QA/Dialogue data from other sources, no extensions/drafts, candidate-only corpus, Taskmaster, SGD, BYU Chit-Chat, MultiWOZ, Open Yap 1K, or otoSpeech were used.

### Deterministic split and provenance

- The builder parses 18 explicit lesson boundaries and assigns whole lessons by SHA-256 rank modulo five, using seed string `loelm-seed-v3:lesson:<lesson-number>`; validation lesson IDs are `4, 10, 11, 17`. Training lesson IDs are `1, 2, 3, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 18`.
- The four held-out lesson texts were excluded from both training corpus and tokenizer fitting. This is a content/lesson holdout within the same first-party document, not a separate source family.
- SFT rows are built from the same lesson bodies with source IDs and lesson-group IDs attached. No lesson group crosses partitions. Exact normalized prompt/response duplicates fail the builder; normalized prompt overlap across train/validation is zero.
- The run-specific source manifest passes `validate_english_manifest`: one English education record, approved exact-file permission, source URL/revision/hash, and attribution present. This confirms documented provenance fields; it is not a legal opinion.

## 3. Tokenizer and dataset integrity validation

### Tokenizer

Trained with the existing redesigned BPE implementation, `loelm/train_tokenizer.py`, from **training text only**:

```sh
PYTHONPATH=loelm .venv/bin/python -m loelm.train_tokenizer \
  --data loelm/training_artifacts/recovery-v3/pretrain_train.txt \
  --output loelm/training_artifacts/recovery-v3/tokenizer-512.json \
  --vocab-size 512 --min-frequency 2
```

IDs verified from the saved JSON: PAD 0, BOS 1, EOS 2, User 3, Assistant 4. Both full train and validation corpora round-trip exactly through BPE decode. Train encodes to 4,317 tokens; validation encodes to 1,527. Re-fitting with the same command to a temporary output reproduced tokenizer SHA-256 `ca56d63c1b145405db4bd4ee1f3fcd050601bd902119e4c29f0d5b727153b5db` exactly.

### Leakage and data checks

- Run-specific manifest validation: pass.
- Source SHA-256 match against rights record and active manifest: pass.
- Train/validation lesson-group overlap: **0**.
- Exact normalized paragraph overlap: **0** (46 train paragraphs vs 15 validation paragraphs).
- Near-duplicate screen: normalized 5-word shingles with Jaccard ≥0.80 across train/validation paragraphs found **0 pairs**. This screen cannot rule out every semantic paraphrase.
- SFT exact normalized prompt/response duplicates: **0** (builder fails closed on any duplicate).
- SFT normalized prompt overlap train/validation: **0**.
- BPE Unicode/byte round-trip: exact for both full corpus files and the tokenizer's built-in Unicode smoke sample.
- Source text was not changed; generated corpora are derived outputs. Original evidence records and source hashes were not edited.

### Sequence lengths and assistant supervision

- Pretraining streams at the trained model context length 128: 4,319 train tokens and 1,529 validation tokens, each well above one context window. The training script adds its BOS/EOS framing.
- SFT row-length audit at context 384: training input lengths min/median/max = 21/32/217; validation = 27/377/384. No answer text was truncated; one long validation prompt required suffix trimming at 384.
- SFT assistant-only mask/EOS audit: all 53 rows encode with prompt/history targets masked, response targets supervised, and EOS as the final supervised target. Responses were not truncated.
- At the actual pretraining checkpoint context 128, 5/46 train and 5/7 validation SFT prompts would need context suffix trimming, although response targets remain intact. The SFT set was **not** used in this pretraining run. This audit is not a reason to claim a completed SFT stage.
- Validation SFT includes no conversation rows. Thus it cannot support a conversation SFT loss comparison or conversational quality claim.

## 4. Controlled experimental training run

**Decision: proceed with one small, isolated pretraining-only research run** because the exact first-party Seed permission, source hash, split, tokenizer and technical validation are available. This is a technical corpus/model experiment on a tiny source, not a pilot demonstrating competence. No SFT fine-tuning was run.

Exact command:

```sh
PYTHONPATH=loelm .venv/bin/python -m loelm.train_seed_recovery_v3
```

Runner: `loelm/train_seed_recovery_v3.py`; SHA-256 `e5d1ad725726f9f054f9ebca7956c6da05eb184eaca1ee1484679210683c4aef`.

- Checkpoint: `loelm/experimental_runs/recovery-v3/loelm-seed-recovery-v3.pt`
- SHA-256: `5385a5229ce324a54317cb18a16c4b0b7b16861ed85b561c09ccaef959fab05e`
- CPU: Intel Xeon Processor @ 2.60 GHz, 2 visible CPUs; PyTorch 2.16.0; Python 3.11.
- From-scratch architecture: BPE vocab 512, context 128, embedding 64, 4 heads, 2 layers, dropout 0.1; 141,056 parameters.
- 80 optimizer steps; seed 3306; batch size 2; AdamW LR 0.0003; 8-step warmup; cosine decay to 0.1× LR; eval every 10 steps, 8 batches; reported training duration 2.2 seconds.
- Training/validation tokens: 4,319 / 1,529.
- Loss: initial train 6.2588, initial validation 6.2545; at steps 10/20/30/40/50/60/70/80, train = 6.1101/5.9914/5.8873/5.8060/5.7355/5.7054/5.6914/5.6790; validation = 6.1121/5.9917/5.8933/5.7981/5.7435/5.7279/5.6822/5.6669. Best observed validation loss 5.6669 at step 80. All metrics finite; no instability/collapse in the scalar training objective.
- Checkpoint metadata records source/train/validation/manifest hashes, architecture, tokenizer serialization, seed, run config, and `experimental_only=true`, `production_approval=false`, `deployment_authorized=false`.
- Reloaded the new checkpoint and its bundled BPE tokenizer successfully (both vocab size 512); explicitly verified the inference guard rejects it with `Experimental-only LoeLM checkpoints cannot be loaded by the inference service.` It remains separate from the running baseline.

The validation corpus is four disjoint lessons but from the same short document and same author. It is useful as held-out text for a limited corpus-LM run, **not independent source-level validation and not independent conversational evaluation**. No separate held-out human-rated evaluation was run. Falling loss is not evidence that this model will answer questions well.

## 5. Reproduction and next step

Deterministic artifact rebuild:

```sh
PYTHONPATH=loelm .venv/bin/python -m loelm.rebuild_seed_experiment_v3
PYTHONPATH=loelm .venv/bin/python -m loelm.train_tokenizer \
  --data loelm/training_artifacts/recovery-v3/pretrain_train.txt \
  --output loelm/training_artifacts/recovery-v3/tokenizer-512.json \
  --vocab-size 512 --min-frequency 2
```

The corpus builder was run twice; train, validation, SFT, manifest and build-metadata hashes matched. Tokenizer refit reproduced its hash. The training output path refuses overwrite; use a new run name for any future run. Do not run a second training experiment before evaluating this first checkpoint.

Baseline staging process is still running on port 8123. Neither `loelm/checkpoints/loelm-en-v2.pt` nor `loelm/checkpoints/loelm-en-first.pt` was modified. This new candidate is separate and guarded experimental-only; do not load it into production or the baseline staging API.

Before considering another training stage, evaluate this candidate's actual generations against the baseline and score the separate reviewer prompts without training on them. Any new source additions require their own permission/provenance review and source-level split. English remains the only target language.
