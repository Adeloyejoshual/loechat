# LoeLM Experimental Training & Deployment Test v1

**Decision: BLOCKED — no compliant first run can be evaluated from the verified local artifacts.** This is a fail-closed assessment, not a successful training/deployment report. The user-authorized controlled run was not started because the minimum data and validation prerequisites are not met. No inference-generation run or staging deployment was performed.

## Executive result

The source-level review found two records suitable for the existing structured SFT builder: the first-party Basic English Seed and The Turing Way FAQ. Their manifest records are marked approved and their permitted-use declarations are recorded. That does not establish a sufficiently broad or independently evaluable training candidate. The prior readiness audit counts only 89 SFT rows (76 train / 13 development), with eight training and three development dialogue replies. Its development examples overlap source documents used for pretraining/tokenizer fitting. The redesign pretraining inputs and their exact training text are absent from the checked workspace, and the redesigned wrapper pins the aggregate candidate corpus rather than a source-filtered, Taskmaster-free pilot corpus.

A run on these artifacts would therefore either lack reproducible eligible pretraining text, use a contaminated development split as validation, or overstate what the tiny dialogue subset demonstrates. None is acceptable for the requested train/validation monitoring and generation comparison. No synthetic or duplicated dialogue was created to fill this gap.

## Scope and source audit

The active source manifest is `loelm/data_sources_en_candidate.csv`. Its broad candidate status is not blanket authorization to use every record for this task. The source filters requested here remain binding: SGD, BYU Chit-Chat, MultiWOZ, Open Yap 1K, otoSpeech, pending sources, and any source with unresolved rights are excluded. No excluded source was used or promoted.

| Material | Finding for this test |
|---|---|
| Basic English Seed | Manifest record is approved with first-party permission recorded; exact source hash in the manifest is `3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af`. Suitable to consider as a small supervised source, but not independently sufficient for broad conversational competence or clean validation. |
| The Turing Way FAQ | Manifest record is approved under CC BY 4.0; record hash is `1911c5a971e9839eb50ce76ca600ca771a2426d82feb161a71358f387d77dd8a`. The pinned source was retrievable and the local extraction reproduced 7,653 UTF-8 bytes (SHA-256 `f3b8b24f049ec2a38e9e1495c71e99643df49f05d6dc18faa803dff0505ecd97`). Its narrow project-specific answers do not substitute for natural conversation data. Attribution must be retained in any future use. |
| SGD and the other explicitly excluded/pending sources | Excluded. No artifact was used to bypass the source conditions. |
| Taskmaster | Although it appears approved in the broad candidate manifest, the existing readiness audit flags it as unsuitable for this experimental conversational pilot; it is also pinned inside the redesigned pretraining wrapper's aggregate-input assumptions. The wrapper was not invoked. A future pilot must exclude it from **all** pilot training and tokenizer-fit inputs unless the user separately changes that constraint after review. |
| Basic English Extension / proposed lessons | Rights/content status unresolved or draft; not eligible for this run. |
| Candidate aggregate pretraining corpora and tokenizer-fit text | The expected generated paths (`candidate_training.txt`, `candidate_validation.txt`, modern pretrain splits, and redesign run artifacts) were not present in the checked workspace. A wrapper's pinned paths/configuration are not a substitute for verifying source text and hashes. |

Rights statements above summarize source records and prior audits; they are not independent legal advice or a commercial-clearance determination.

## Data readiness and validation gate

The prior reproducible readiness result in `loelm/LOELM_PILOT_READINESS_V1.md` is the controlling detailed audit:

- 89 structured SFT rows total: 76 train and 13 development.
- Training: 63 QA, 5 explanations, 8 dialogue turns. Development: 9 QA, 1 explanation, 3 dialogue turns.
- The split has no exact prompt overlap or source-group overlap within SFT, but both partitions derive from documents also present in the pretraining corpus/tokenizer fit. Therefore the 13 development rows are **not independent validation** for a new model trained on that corpus.
- The held-out qualitative reviewer prompts have no gold answers and are not a substitute for a clean loss-validation corpus. The prior report says reviewer prompts are separate; no generation/rating run was performed here.
- No verified source-level pilot manifest was found that excludes Taskmaster from both pretraining and tokenizer fitting while keeping a disjoint, sufficiently useful validation corpus out of training and tokenizer fitting.

Accordingly, there is no compliant first-run candidate on which train/validation loss can support a meaningful stop decision. QA and conversational data remain distinct; QA is not counted as conversational competence.

## Training configuration, metrics, and checkpoint

**Not run.** No training configuration was launched, no seed/duration/hardware metrics were collected, and no new checkpoint exists for this task. This report intentionally does not invent configuration values, loss curves, a checkpoint hash, or a successful stop condition. The redesigned format's BPE/User-Assistant/EOS and assistant-only loss requirements remain applicable to a future eligible run, but were not exercised in training.

Protected checkpoint hashes were not changed by this task:

- `loelm-en-v2.pt`: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- Existing experimental candidate (as recorded by the prior readiness audit): `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`

No existing checkpoint was overwritten, promoted, or used as a warm start. No production/default checkpoint selection was changed.

## Generation evaluation and baseline comparison

**Not run.** No test prompts were submitted to a model and no outputs are represented as model generations. Therefore there are no observed results for greetings, natural conversation, follow-ups/context retention, simple facts, arithmetic, grammar, uncertainty, repetition, coherence, hallucination, or EOS behavior. There is no new-vs-baseline comparison. The sealed/reviewer evaluation materials were not modified or exposed.

A future evaluation must run the exact same prompt set against the chosen experimental checkpoint and a named baseline, preserve raw outputs, record decoding/configuration, and score correctness, relevance, coherence, repetition/collapse, uncertainty, and EOS behavior. Human review remains necessary; a loss metric alone is inadequate.

## Deployment and staging

**No staging configuration was added or changed.** No service was started and no deployment was attempted. Existing inference code requires an explicitly configured checkpoint and API key and rejects experimental checkpoints; those protections were left intact. There is no staging endpoint or staging model to test, and no production default was changed.

If a later run passes the data gate and is evaluated, staging must be a separate opt-in configuration, not a production promotion. It must pin a checkpoint and its matching tokenizer/format, clearly identify generated model replies rather than hardcoded responses, retain health/error handling and bounded generation, avoid logging source payloads or credentials, and remain explicitly experimental. Production readiness and commercial dataset clearance are out of scope and are not established by this report.

## Required gates before reconsidering the first run

1. Build a pilot-specific source manifest and corpus from already-admitted permitted sources only; explicitly exclude SGD and all other excluded/pending material. Exclude Taskmaster from every pilot training and tokenizer-fit input for this experiment.
2. Obtain or build reproducible local source payloads with exact hashes and attribution metadata. Keep QA and dialogue categories separate; do not duplicate or synthesize dialogue to inflate counts.
3. Establish a source/document-held-out validation split **before** tokenizer fitting and training. Validation text must be absent from both training text and tokenizer fit. Do not repurpose sealed evaluation prompts as training or loss-validation data.
4. Add sufficient permitted, reviewed conversational material to justify a conversational experiment, or explicitly narrow the test claim to a small-format/overfit demonstration rather than competence. The current 8/3 dialogue counts do not support a competence claim.
5. Rerun rights/provenance, deduplication, PII, source-group split, assistant-only target/EOS, tokenizer/model compatibility, and resource checks. Keep a machine-readable configuration and source/hash ledger.
6. Only after these gates pass, run one isolated controlled experiment with a new output path, periodic metrics and predeclared stop criteria. Preserve every checkpoint; then perform the actual generation and baseline evaluation before considering separate experimental staging.

## Integrity statement

This report documents a blocked attempt, not a completed experimental training or deployment test. No training, inference-generation, or deployment command was run for this task; no checkpoint was created or modified; source records and protected evaluation materials were preserved. No claim of production readiness, model competence, or commercial data clearance is made.
