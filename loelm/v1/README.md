# LoeLM V1 Unified Development Pipeline

Single primary English model lineage (`LoeLM-V1`), trained from scratch with zero paid AI API dependencies.

## Specifications
- **Architecture:** Decoder-only Transformer (`loelm/model.py`)
- **Parameters:** ~10,183,680 (`vocab=8192`, `ctx=512`, `dim=320`, `heads=5`, `layers=6`)
- **Tokenizer:** Byte-level BPE (`vocab_size=8192`) with `PAD`, `BOS`, `EOS`, `User:`, `Assistant:`
- **Conversation format:** `loelm/conversation_format.py` (`User: ...\nAssistant:`)
- **Protected backups (never overwritten):** `loelm/checkpoints/loelm-en-v2.pt`, `loelm/checkpoints/loelm-en-first.pt`

## Files
- `loelm/v1/config.py` — Unified model & training configuration, protected checkpoint guard, excluded-source guard.
- `loelm/v1/prepare_dataset_v1.py` — Strict pretraining dataset builder: requires `dataset_name`, `file_name`, `source_url`, `rights_review_status=approved`, `language_code=en`, valid 64-hex `content_sha256` matching file bytes, **and an approved human permission-register entry for the exact document version** (`--permission-register`, optionally pinned); excludes Taskmaster/banned sources; filters low-quality text; deduplicates by SHA-256; rejects duplicate document IDs; splits at document level; checks leakage.
- `loelm/v1/prepare_sft_dataset_v1.py` — Multi-turn SFT dataset builder: accepts `{prompt, response}` or `{messages: [{role, content}, ...]}`, requires `--permission-register` with one exact approved entry per record binding its stable `document_id`, canonical record `content_sha256`, `source`, and input file name (a row-level `rights_review_status=approved` alone is never sufficient), rejects missing/pending/rejected/mismatched/duplicate provenance plus malformed/empty/duplicated/excluded/eval-contaminated rows, splits at conversation level, writes `sft_train.jsonl`, `sft_validation.jsonl`, and schema-2 `sft_dataset_report.json` (policy `permission-register-approved-sft-v1`, register SHA-256 recorded).
- `loelm/v1/train_tokenizer_v1.py` — BPE tokenizer trainer (`vocab_size=8192`) fitted on `train.txt` only.
- `loelm/v1/train_v1.py` — GPU-ready pretraining script (auto GPU detection, BF16/FP16/FP32, grad accum, grad clipping, warmup + cosine LR, atomic checkpointing, exact `--resume`, JSONL metrics).
- `loelm/v1/finetune_v1.py` — GPU-ready SFT runner reusing `loelm/finetune.py` (`read_jsonl`, `encode_instruction`): assistant-only masked loss including EOS, atomic checkpointing, exact `--resume`, inference-compatible checkpoint format.
- `loelm/v1/LoeLM_V1_Colab.ipynb` — Google Colab GPU notebook with Drive persistence for pretraining, SFT, generation testing, and blind evaluation.
- `loelm/v1/test_v1_pipeline.py` — Automated CPU smoke & integration tests.
- `loelm/v1/DATASET_ACQUISITION.md` — Verified Phase 2 dataset catalog, licenses, exclusions, storage & GPU estimates.
- `loelm/v1/dataset_manifest_v1_template.csv` — Strict SHA-256 acquisition manifest template (fails closed until locally hashed and approved).
- `loelm/v1/permission_register.py` — Human permission-register loader/validator: binds each exact document version to source identity, licence/permission basis, evidence location, reviewer, and verification status. Never derives approval from licence labels.
- `loelm/v1/reproducible_build.py` — Pinned-manifest creation (`pin`, `canonicalize`) and independent rebuild verification (`verify`, `compare`) with corruption and split-leakage detection.
- `loelm/v1/pinned_dataset/` — Small pinned first-party dataset (20 documents) with register, canonical manifest + pin, a matching two-build rebuild report, and a human review/verification record (`REVIEW_RECORD.md`); CI re-verifies the committed artifacts end-to-end. Reproducible and permission-recorded for its exact first-party bytes — a controls fixture, not training data.
- `loelm/v1/acquired_dataset/` + `loelm/v1/acquire_pride_and_prejudice.py` — First independently evidenced acquisition: Standard Ebooks *Pride and Prejudice* at a pinned commit (archive + licence hashes verified fail-closed; upstream licence/colophon/production notes retained byte-for-byte in `evidence/`), 61 chapter documents with a human permitted-use review (`LICENCE_REVIEW.md`), pinned manifest/register, and a matching two-build rebuild report. Permission-evidenced and reproducible is not a training decision.
- `loelm/v1/acquired_dataset/huckleberry-finn/` + `loelm/v1/acquire_standard_ebooks.py` — Corpus expansion: Twain's *Huckleberry Finn* (American vernacular, adventure/satire) acquired by the same pinned/evidence/review/pin/rebuild procedure (43 chapters, own `LICENCE_REVIEW.md`). Separate pins per source; no combined training corpus is created yet.
- `loelm/v1/independent_evaluation/` + `loelm/v1/build_independent_evaluation.py` — Independent evaluation design: *Frankenstein* (1831 text) reserved **eval-only**, quarantined from all training artifacts by CI tests; 40 held-out texts + 53 continuation items with recorded provenance. Complements (does not replace) the frozen `loelm/evaluation/` suite.
- `loelm/v1/audit_corpus_quality.py` + `loelm/v1/CORPUS_QUALITY_AUDIT.md` (+ `.json`) — Milestone 54 corpus quality audit: reproducible measurements (pins/provenance verification, size/vocabulary/lengths, duplicates & near-duplicates, split separation, source/genre balance, eval-overlap screens, weaknesses). Read-only; no training or tokenizer fitting.
- `loelm/v1/analyze_data_quality.py` + `loelm/v1/DATA_QUALITY_REMEDIATION_DESIGN.md` (+ `data_quality_analysis_55a.json`) — Milestone 55A data-quality remediation *design* (investigation only): measured evidence and proposed decisions for U+2060 word-joiner policy, blockquote extraction, and short-dialogue filtering. Nothing implemented; awaits human approval before any 55B change.
- `loelm/v1/normalization_policy.py` + `loelm/v1/NORMALIZATION_POLICY.md` — Milestone 55B decision R1 (U+2060): **deferred**. Versioned policy `u2060-context-aware-v1` designed as pure, unwired functions (preserves the 12 intra-word `⸺⁠shire` cases); original pinned payloads untouched. Any future use requires a new pinned generation with its own manifest/hashes/rebuild verification.
- `loelm/v1/run_preparation_experiment_55b.py` + `loelm/v1/PREPARATION_EXPERIMENT_55B.md` (+ `.json`) — Milestone 55B decision R3 approved for experiment only: merge-adjacent grouping implemented in `prepare_dataset_v1.py` as an opt-in, default-OFF variant (thresholds unchanged, never across files, per-group provenance sidecar; experimental reports are rejected by `prepared_inputs.verified_splits`). Reproducible comparison vs canonical preparation: recovered dialogue, counts, length distributions, duplicates, leakage. R2 (blockquote) closed as misdiagnosed; extractor unchanged.
- `loelm/v1/REPRODUCIBILITY.md` — Clean-environment rebuild procedure. `loelm/v1/DATASET_REPRODUCIBILITY_AUDIT.md` — acquisition/reproducibility gap audit for this milestone.

## Resume checkpoint trust
Use a current, patched PyTorch and only checkpoints from trusted writers. Both
runners load tensors and built-in training state with `weights_only=True`; they
never fall back to unrestricted pickle. This is not a sandbox or a size limit.
For Drive resumes, pass `--resume PATH --expected-resume-sha256 HEX` using a
digest recorded independently when the checkpoint was trusted. Pinned loads use
local temporary disk space about the size of the checkpoint. The notebook asks for an explicit mode and pin; the CLI also refuses unpinned
checkpoint reads under the standard `/content/drive` mount. For fresh SFT use
`--base-checkpoint PATH --expected-base-sha256 HEX`. Unpinned trusted-local CLI
loads remain compatible but do **not** verify integrity. Pin inputs on custom mounts too.

Use the notebook from an independently reviewed revision including these changes.
Enter that full commit ID when prompted. The notebook clones a fresh local checkout
and checks HEAD and cleanliness before dependency installation, tests and training.
Do not obtain the expected digest by hashing a suspect Drive file or a sidecar on
the same shared Drive. Record it separately when the checkpoint is known good.

Exact SFT resume needs a complete V1 SFT payload, compatible device/scaler state,
the original data and the same run settings (the LR schedule is recomputed from
step and CLI settings). A weights-only model is a fresh start, not a resume.
Checkpoint writes use a unique private file in the output directory, flush and
replace the destination atomically on filesystems supporting `os.replace`. Keep
that directory private and single-writer. A hard runtime kill can leave a temporary
file; Python exception cleanup cannot run after process death.

## Trust the preparation output, not an arbitrary text file
Prepare from a reviewed manifest under your control. Review the builder report
(including rejected sources, accepted counts and leakage result); independently
retain its printed SHA-256 in your run record. Only the schema-4 V1 report from
this builder is accepted. It pins the SHA-256 of the exact manifest snapshot, the permission register, and the split bytes. Re-prepare older datasets. The SFT builder follows the same rule: its schema-2 report (`permission-register-approved-sft-v1`) records the permission-register SHA-256 and per-record `document_id`/`content_sha256` bindings; schema-1 SFT reports carry no register binding and must be re-prepared. For real SFT preparation an independently recorded register pin is required procedure (record the register SHA-256 outside Drive at review time and pass `--expected-permission-register-sha256`; never hash the register copy being loaded to obtain it). The flag is optional in code so test fixtures can run unpinned, and an unpinned run does not verify register integrity. V1 tokenizer fitting and
pretraining require `--expected-report-sha256` from that record, with `train.txt`
and `validation.txt` beside the same `dataset_report.json`. Do not compute the
expected digest from an untrusted copy at load time. Neither a hash nor the
builder adjudicates underlying copyright; the review decision is human.

## Execution Order
```bash
# 1. CPU smoke & integration tests
.venv/bin/python -m unittest discover -s loelm/v1 -p "test_*.py" -v

# 2. Prepare clean, Taskmaster-free pretraining dataset (strict SHA-256 provenance).
#    Every accepted document also needs an approved permission-register entry;
#    see REPRODUCIBILITY.md for the pinned small dataset and rebuild checks.
python loelm/v1/prepare_dataset_v1.py \
  --manifest "$REVIEWED_MANIFEST_CSV" --expected-manifest-sha256 "$TRUSTED_MANIFEST_SHA256" \
  --permission-register "$REVIEWED_PERMISSION_REGISTER_CSV" --expected-permission-register-sha256 "$TRUSTED_REGISTER_SHA256" \
  --payload-dir /content/drive/MyDrive/loelm_v1/raw_payloads \
  --output-dir /content/drive/MyDrive/loelm_v1/dataset

# 3. Train BPE tokenizer on train.txt ONLY
python loelm/v1/train_tokenizer_v1.py \
  --expected-report-sha256 "$TRUSTED_REPORT_SHA256" \
  --train-text /content/drive/MyDrive/loelm_v1/dataset/train.txt \
  --output /content/drive/MyDrive/loelm_v1/tokenizer/tokenizer-8192.json \
  --vocab-size 8192

# 4. Pretrain (to resume: add --resume PATH --expected-resume-sha256 "$TRUSTED_RESUME_SHA256")
python loelm/v1/train_v1.py \
  --expected-report-sha256 "$TRUSTED_REPORT_SHA256" \
  --train-text /content/drive/MyDrive/loelm_v1/dataset/train.txt \
  --val-text /content/drive/MyDrive/loelm_v1/dataset/validation.txt \
  --tokenizer /content/drive/MyDrive/loelm_v1/tokenizer/tokenizer-8192.json \
  --checkpoint-dir /content/drive/MyDrive/loelm_v1/checkpoints \
  --device auto --precision auto --micro-batch-size 8 --grad-accum 4 --max-steps 20000

# 5. Prepare multi-turn SFT dataset. Each record needs a stable document_id
#    and an approved register entry for its exact canonical content hash;
#    a row-level rights_review_status=approved alone never accepts a record.
python loelm/v1/prepare_sft_dataset_v1.py \
  --input /content/drive/MyDrive/loelm_v1/raw_sft.jsonl \
  --permission-register "$REVIEWED_SFT_PERMISSION_REGISTER_CSV" --expected-permission-register-sha256 "$TRUSTED_SFT_REGISTER_SHA256" \
  --output-dir /content/drive/MyDrive/loelm_v1/sft_dataset

# 6. Fresh SFT (for resume, replace the two base flags with the two resume flags)
python loelm/v1/finetune_v1.py \
  --base-checkpoint /content/drive/MyDrive/loelm_v1/checkpoints/best.pt --expected-base-sha256 "$TRUSTED_BASE_SHA256" \
  --train-jsonl /content/drive/MyDrive/loelm_v1/sft_dataset/sft_train.jsonl \
  --val-jsonl /content/drive/MyDrive/loelm_v1/sft_dataset/sft_validation.jsonl \
  --checkpoint-dir /content/drive/MyDrive/loelm_v1/sft_checkpoints \
  --device auto --precision auto --micro-batch-size 4 --grad-accum 4 --max-steps 2000

# 7. Blind evaluation (existing repo tools)
python -m loelm.evaluate_prompts \
  --checkpoint /content/drive/MyDrive/loelm_v1/sft_checkpoints/best_sft.pt \
  --prompts loelm/evaluation/conversation.jsonl \
  --device auto --max-new-tokens 80
```

## Tested vs. Untested
- **Tested on CPU:** Config, protected checkpoint guards, strict provenance rejections, Taskmaster exclusion, quality filter, dedup, leak checks, BPE tokenizer training/round-trip/role markers, pretraining save & exact resume, SFT dataset prep, pretrain → SFT load → SFT save/resume → inference-compatible checkpoint load & generation.
- **Not yet tested (requires GPU & real corpus):** Full ~10M parameter pretraining run, CUDA BF16/FP16 `GradScaler` execution path, large-scale SFT quality, and blind human conversation scores.
