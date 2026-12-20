# LoeLM Pilot Readiness v1 — final gate

**Decision: STOP — not ready for pilot training.** The structural, provenance, permission-record, tokenizer, role-format, EOS, and simple split checks pass on the regenerated dataset. The source-quality and source-level separation checks do not support a credible pilot. No training wrapper was invoked; no checkpoint was written or modified. Existing v2/candidate hashes and the inference guard remain unchanged.

## Readiness checks

| Check | Result | Evidence / caveat |
|---|---|---|
| Source provenance on every SFT row | **Pass** | 89/89 rows have document ID, revision, source URL, licence/permitted-use/attribution fields and source-record ID; row fields match the active manifest. Each source payload hash matches the manifest. |
| Training permission records | **Pass (manifest basis)** | Both SFT sources are active `split=train`, `rights_review_status=approved` records: first-party Basic English Seed (`permission-granted`, attribution required) and The Turing Way FAQ (CC BY 4.0, attribution required). The validator and exact hashes pass. This confirms existing declarations/evidence records; it is not an independent legal opinion. |
| Excluded/pending sources | **Pass for SFT rows** | The structured SFT set uses only the two approved sources above. The 21-row source archive contains only records from the approved active manifest; no OpenStax, pending Lin Says, SENSUS or unresolved source entered it. Taskmaster is still an approved raw-corpus record, but it is intentionally excluded from regenerated structured SFT for quality reasons. |
| User/Assistant formatting | **Pass** | Canonical formatter wraps QA prompts and preserves multi-turn transcripts. BPE role IDs: `User:` 3, `Assistant:` 4. All 89 rows encode with those boundaries. |
| Assistant targets/EOS | **Pass** | All 89 rows encode at context 576; every response target includes a supervised EOS. Prompt/history loss positions are masked. No answer truncation occurred. |
| Empty/malformed/duplicate checks | **Pass after filters** | No empty rows or exact duplicate prompt-response pairs. Three malformed seed candidates were removed: seed line 59 (`Examples:` text misread as QA), line 243 (question followed by “is a polite request”), and line 244 (question embedded in a sentence followed by “is a useful way…”). Two FAQ rows were removed: non-question `ch-bookdash` and an unresolved anchor-only response. |
| Train/development/test prompt separation | **Partial** | 76 train / 13 development rows have no source-group overlap and zero normalized prompt overlap. Both have zero exact normalized prompt overlap with the separate 40-prompt reviewer set. **But** train/development examples come from documents included in the raw pretraining corpus and BPE fit. The 13-row development set is therefore not independent of pretraining/tokenizer exposure and cannot serve as clean validation evidence. The 40-prompt reviewer set is the separate qualitative test; it has no gold answers and needs human ratings. |
| Tokenizer/config compatibility | **Pass as a future config; no checkpoint exists** | BPE is 2,048 IDs; special IDs PAD 0/BOS 1/EOS 2; role IDs 3/4. The experimental pretrainer builds `vocab_size=2048`, `pad_token_id=0`, `max_sequence_length=576`; tokenizer JSON is bundled in the future checkpoint. No pilot checkpoint/config has been created or tested. |
| 576 context through training/inference | **Pass by code inspection/preflight** | Pretrainer defaults to 576; model positional embedding is built from `args.sequence_length`; inference uses `model.config.max_sequence_length` for left truncation and the shared role formatter. Pilot preflight enforces >=512. No model was trained/inferred with this config. |

## Regenerated SFT inventory

- **89 total**: 76 training, 13 development.
- Training: 63 QA, 5 explanations, 8 dialogue turns.
- Development: 9 QA, 1 explanation, 3 dialogue turns.
- Source counts overall: 53 first-party seed rows; 36 Turing Way FAQ rows.
- 21 approved source documents are copied with provenance into `approved_source_documents.jsonl`; the existing raw corpus and protected source/checkpoint files were not changed.
- BPE input length: maximum 275 training positions, 269 development positions; all fit at 576.
- Source-attribution and permission coverage is complete for all retained rows; exact prompt overlaps across train/development and against the separate 40 test prompts are zero.

Reproducible mechanical audit:

```sh
PYTHONPATH=loelm .venv/bin/python loelm/audit_pilot_readiness.py --context 576
```

Its machine-readable result is `loelm/data/pipeline_redesign_v1/readiness_audit.json` (local ignored research output). It reports empty lists/zeroes for hash/eligibility failure, missing provenance, excluded source rows, role boundary failure, unsupervised EOS, duplicate pairs, source-group overlap, prompt overlap, and encoding/context errors.

## Why the pilot is blocked despite mechanical passes

1. **Too few suitable assistant conversations:** only eight conversation turns are in train and three in development, all from four short first-party seed dialogues. The larger 1,167-turn Taskmaster extraction was inspected and removed from SFT because it frequently teaches unsupported real-world actions (booking, ordering, searching), has noisy/incomplete turns, and is domain-specific. It remains in the untouched raw candidate corpus and the current redesigned pretraining wrapper’s pinned corpus; therefore a future pilot using that wrapper would still train on this questionable dialogue source unless the pretraining corpus is rebuilt to omit it or its use is explicitly reviewed and reframed.
2. **Narrow, context-dependent SFT knowledge:** 36/89 retained examples are FAQ answers about The Turing Way project. Seventeen refer to project resources/navigation. Ten of the 36 lack terminal punctuation in the source; some are short pointers rather than self-contained explanations. Adding the project name to the prompt helps scope them, but they are not broad English/science/history instruction data.
3. **Source-level validation leakage:** the candidate base pretraining corpus contains the seed and FAQ source text used to create the SFT development rows; the BPE vocabulary was also fitted on that corpus. A loss on the 13-row development split would overstate held-out performance. A proper pilot needs a document-level split made **before** pretraining and tokenizer fitting, with validation documents/text withheld from both. Do not repurpose any frozen evaluation data.
4. **Test quality measurement is not yet scored:** the independent 40 prompts have no expected answers. They are appropriate for blinded qualitative review, but no pilot generation or human ratings exist yet.

## Required corrections before reconsidering pilot authorization

1. Build a new **pilot-specific, source-level split and manifest** from approved materials: keep validation documents out of pretraining and BPE fitting; keep the separate 40-prompt reviewer test untouched. Preserve the current source manifest and aggregate corpus files.
2. Either exclude Taskmaster from *all* pilot corpora (including the raw pretraining subset), or conduct an explicit suitability review and retain only appropriately scoped turns with no unsupported booking/transaction claims. If excluded, record its ID/reason in the new pilot manifest/report.
3. Add substantially more human-reviewed, source-permitted general conversation and explanation/QA examples across greetings, everyday talk, grammar, general knowledge, science and history. Each row must carry the same source/licence/attribution evidence; avoid filling gaps with canned answers or synthetic test targets.
4. Have a reviewer examine all generated training/development rows and record acceptance/rejection reasons, especially source answer quality, privacy/redactions, stale links, dialogue role mapping, and context sufficiency. Re-run deduplication, malformed-row checks, token-length audit and group-level split tests afterward.
5. Create an independent validation set from the withheld documents, then rerun tokenizer fitting on training-only text. Re-run the 576-context compatibility/resource probe and guard preflight. Only then consider a small isolated pretraining+SFT pilot; evaluate on the 40 separate prompts with blinded relevance/coherence/correctness/repetition/EOS ratings and compare against v2. Keep every output under `loelm/experimental_runs/`, retain `experimental_only=true`, and do not promote automatically.

## Integrity and artifacts

Final generated SFT hashes:
- train: `b57aaf1fbf30d21bfc69c1f71788054e314197da6c19f3f4ec44b8ff6892b2b4`
- validation: `4a0d4fcfdbdc7b5dd012ccf3794587ccfc4b6e933899db68a31aa78ee8fc48c6`
- approved source archive: `20f6efb70627dc5fc6e2328b8042241db8b3b393e05bb064ef337d2ddc832ecb`
- tokenizer: `7f9e74a41fe371a3253e1c8514cfdc7b09093d74368afccf485ab5c313ba3a37`
- reviewer prompts: `b0990b25537df2fe4a897023e82ca065bd3d74782605208cbc2c95f6176cc272`

Protected checkpoints remain unchanged:
- v2: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- experimental candidate: `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`

**No pilot was started. No checkpoint was trained, changed, or promoted.**