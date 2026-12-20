# LoeLM SFT Dataset Expansion v1 — source and readiness record

**Status: expansion blocked on source acquisition and source-level holdout; no pilot training.** This work did not pad the current 89-row SFT set with invented or weak examples. We investigated additional public English dialogue/SFT sources, verified the official source-repository evidence available through GitHub, and identified the data access and legal-evidence boundary. No external dataset was copied into the training tree or authorized by this report.

## Candidate sources investigated

| Dataset | Evidence found | Rights / training assessment | Disposition |
|---|---|---|---|
| OpenAssistant OASST1 | Dataset card names Apache-2.0 and describes 88,838 messages / 10,364 ready trees. The OASST paper says the dataset is released under a permissive licence, describes human-submitted/crowdsourced content, and explicitly reports SFT training on OASST. Primary references: [dataset card](https://huggingface.co/datasets/OpenAssistant/oasst1), [paper](https://arxiv.org/abs/2304.07327), [Open Assistant GitHub repository](https://github.com/LAION-AI/Open-Assistant). | Strongest candidate for permission to use the dataset for model training. However, a repository/card-level Apache-2.0 label and authors' release statement do not independently resolve every contributor's rights, privacy/PII risk, or the exact scope of licence over each user-submitted record. It remains **candidate / not admitted** pending an owner-approved rights decision and record-level privacy/quality review. English can be filtered by record language. | The payload is hosted on Hugging Face, which is outside this workspace's permitted outbound hosts; it was not downloaded, hashed or screened. No derived rows are included. Must acquire later from an authorized environment, pin revision, verify the official license/card and file hashes, preserve source message IDs, and review records before approval. |
| Databricks Dolly-15k | Official [Databricks repository](https://github.com/databrickslabs/dolly) says 15k employee-generated instruction/response records, covering brainstorming, classification, closed/open QA, generation, extraction and summarization; it describes the data as CC-BY-SA. Official `data/README.md` states the payload is now hosted on Hugging Face. Pinned GitHub repository HEAD inspected: `e2d664ddf06e0723d818dc56d6c522ead4bd881d`; its LICENSE file is Apache-2.0 for repository software. | The data's CC-BY-SA-3.0 is distinct from the repository software Apache license. Share-alike attribution obligations and derivative-dataset/model implications require an explicit owner decision. Mostly instruction/QA, not natural multi-turn conversation. | Candidate only; payload unavailable from the permitted outbound hosts and not acquired or hash-verified. Do not mistake software LICENSE for dataset rights. |
| DailyDialog | Public search results report CC-BY-NC-SA 4.0. | Non-commercial/share-alike terms conflict with unrestricted training goals. | Reject for now; no import. |
| Taskmaster-1, -2, -4 | Existing pinned source register records release-specific CC BY 4.0 README evidence and the local separated split artifacts identify only `tm1-self`, `tm1-woz`, `tm2`, and `tm4` (no `tm3`). | The dataset-level CC BY 4.0 evidence is recorded locally. Quality concern remains: task-oriented scripts often imply booking, ordering, searching, or live service actions the model cannot perform. | Not expanded into SFT in this pass. Taskmaster-3 remains excluded from SFT and pretraining pending independent suitability and permission establishment. Current pretraining artifacts were not changed. |

## Why the requested expansion is not yet complete

The only substantial verified natural dialogue corpus already available locally is Taskmaster-1/2/4, and it is heavily task-oriented. Turning it into many more SFT examples without full conversation review would reproduce precisely the unsupported-action and narrow-domain quality risk identified in Pilot Readiness v1. The best additional natural multi-turn candidate is OASST1, but its payload cannot be fetched from this sandbox's allowed network hosts. Dolly-15k is a promising QA/instruction supplement, but likewise unavailable here, has share-alike obligations, and is not a natural conversation corpus.

Thus no honest figures for **new independently sourced conversations, turns, training examples or development examples** can be reported yet: zero new external-source conversations have been admitted. Current previous-build counts (89 rows / 11 dialogue responses) are not an expanded dataset and are not being represented as one.

## New contamination-aware audit

`loelm/audit_pilot_readiness.py` now distinguishes:

- row/source-record overlap between training and development;
- development source-family presence in the active pretraining/source manifest; and
- exact normalized development prompt/response text found in the pretraining text or tokenizer-fit corpus.

This intentionally flags a split as contaminated when merely changing row IDs would hide common source-family exposure. The audit remains evidence-limited: exact text scanning does not detect paraphrase, semantic memorization, duplicate passages with altered punctuation, or exposure through undocumented corpora. It cannot declare independent evaluation until source IDs and corpus manifests are complete and the development source is provably excluded from both tokenizer and model training.

Run with explicit exposure inputs when available:

```sh
PYTHONPATH=loelm .venv/bin/python loelm/audit_pilot_readiness.py \
  --context 576 \
  --exposure-manifest loelm/data/modern/manifest.json \
  --pretraining-text loelm/data/modern/pretrain_train.txt \
  --tokenizer-fit-text loelm/data/candidate_training.txt
```

## Required before reopening expansion / pilot gates

1. Acquire OASST1 and/or Dolly artifacts from a network-authorized environment; pin an immutable revision and record file, license, card and source hashes. Preserve license notice and message-level source IDs.
2. Obtain explicit owner review of dataset license scope (including user-contributed OASST records and Dolly share-alike consequences); do not promote `candidate` records to approved automatically.
3. Apply English-only, deletion/moderation, PII, high-stakes-content, quality, malformed-turn and near-duplicate screens. Human-review a stratified sample and all flagged examples before import.
4. Create source-family and document/conversation-level splits **before tokenizer fitting and pretraining**. Reserve the independent development source entirely from both. Keep the frozen 40 reviewer prompts outside all corpus builders and verify exact plus near-duplicate/semantic overlap separately.
5. Expand from reviewed records only; retain provenance/licence/attribution per assistant turn, keep assistant-only loss and explicit EOS, and re-run the 576-token length/context audit. Do not change the 576-token configuration without measured evidence.
6. Only when the dataset has broad source/domain diversity and genuinely independent evaluation evidence, request separate explicit pilot authorization. Preserve all checkpoint hashes and experimental-only restrictions meanwhile.

No checkpoints, raw candidate corpora, reviewer prompts or model training were changed by this expansion research.