# LoeLM data-readiness baseline

**Current milestone:** complete an isolated English-language research candidate and prepare it for evaluation. The existing candidate corpus was expanded from the previously approved source inventory, with exact pinned revisions, per-source records, and held-out source splits. This is not a production or deployment approval.

## Current status (2026-12-19)

| Item | Status |
| --- | --- |
| Active candidate manifest (`data_sources_en_candidate.csv`) | 21 document-level records across 17 distinct sources; manifest validates |
| Training corpus | 674,321 whitespace-delimited words; 4,108,953 byte-token IDs including BOS/EOS |
| Category coverage | All six categories present; counts and shares are in `CANDIDATE_CORPUS_BUILD.md` |
| Structural readiness | Pass: all local text files hash-verified, all categories present, and source count exceeds the floor |
| Numeric/source mix checks | Pass under the recorded pilot policy: >=100,000 words, each category >=0.5%, no category >60%, and no source >45% |
| Train/validation/test leakage | Zero exact normalized-paragraph overlap across the prepared splits; document/conversation hashing is used |
| Source classifications | 17 approved and included; 6 excluded; 6 pending; details in `CANDIDATE_CORPUS_BUILD.md` |
| New training run | Completed as an isolated experimental candidate; not production-approved or deployment-authorized |
| `loelm-en-v2.pt`, production checkpoints, frozen evaluation files | Preserved unchanged and excluded from training data |
| Independent human evaluation | Still required before deployment consideration; existing pilot evaluation data remains frozen and untouched |

The readiness result is **true for the isolated candidate training gate** after manifest validation, local hash checks, category/source coverage, numeric mix checks, and split-disjointness checks. It does not certify factuality, instruction quality, legal outcomes beyond the documented source terms, or deployment quality. The model's training loss is not evidence of useful conversation behavior.

## Provenance and safeguards

- `data_sources_en_candidate.csv` is the authoritative document-level source/rights manifest. The existing validator is unchanged.
- `build_verified_english_candidate.py` constructs source-specific training records from the pinned, previously approved sources in `MODERN_DATA_SOURCES.md`. It preserves source names, revisions, hashes, attribution, and licence references. Public contact emails and phone numbers are redacted from the acquired text.
- `prepare_modern_corpus.py` produces deterministic document/conversation splits. `build_verified_english_candidate.py` retains only train records in the candidate manifest and keeps validation/test text separate.
- Evaluation prompts/files remain outside the candidate corpus, validation corpus, tokenizer fitting, and training scripts.
- The new checkpoint is stored under `loelm/experimental_runs/`, carries `experimental_only=true`, and is rejected by inference guards. Keep v2 and production checkpoints unchanged.

Unresolved, unverified, or out-of-scope sources remain outside the active manifest. See `CANDIDATE_CORPUS_BUILD.md` for the exact approved/excluded/pending classifications and the run record. Existing review-queue blockers are retained in `DATA_SOURCE_REVIEW_BLOCKERS.md`; they do not override the explicit statuses recorded for this candidate.
