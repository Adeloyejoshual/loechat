# Source eligibility audit — 2026-12-19

## Scope and preservation

- The Lin Says review queue's 36 old `approved` statuses were moved to `pending-human-review` with an audit-hold note; its original rows are preserved verbatim at `audit_archive/lin_says_dialogue_pilot_pre_eligibility_audit.csv`.
- The 35-row candidate manifest as found at audit start is preserved verbatim at `audit_archive/data_sources_en_candidate_pre_eligibility_audit.csv`.
- The active `data_sources_en_candidate.csv` now has its original header and zero rows. No sources currently meet the tightened documented-evidence gate. No checkpoint was edited, and no training was run.

## Counts

- Eligible training sources: **0**.
- Pending/ineligible source records: **36 Lin Says records**. These are not adjudicated as irredeemably rejected; they are withheld pending evidence and/or source-content checks.
- Original candidate-manifest records archived: 35; none passed the new evidence check. The prepared text files are absent from this checkout, so their content hashes cannot currently be verified against local payloads.

## Lin Says candidate-manifest blockers (35 records)

The Lin Says review queue has 36 rows; 35 were in the previous candidate manifest and are archived, while the base `checking-in-at-a-hotel` row remains outside it because the recorded prepared-text SHA-256 did not match. All 36 remain ineligible at this time because:

1. `rights_reviewed_by` is the placeholder `Human reviewer via Arena (name not provided)`, not an individually identifiable reviewer.
2. The pinned review queue's declared licence explicitly says `source-declared; pending human verification`; the candidate rows do not contain a per-document license-evidence URL and verification statement.
3. Review notes do not provide the structured per-document evidence required for license scope, complete-content review, third-party rights, attribution verification, and (for `commercial`) commercial-training permission.
4. The 35 corresponding prepared `.txt` payloads are absent from `loelm/data/` in this checkout. The repository status report also says they must be reconstructed and hash-verified before use.
5. The base `checking-in-at-a-hotel` prepared text has a known SHA-256 mismatch against its manifest and must remain excluded until resolved from the pinned source.
6. The slice is one source and one category only; that remains a corpus-balance blocker even if the rights and text checks are later completed.

## Validator and checkpoint status

- The evidence URL checks are structural: they require HTTPS evidence references recorded in the source-level notes, but do not independently adjudicate legal meaning or fetch/verify the external pages. Human review remains mandatory.
- The manifest validator now requires explicit per-document evidence lines for licence scope, content completeness, third-party rights, and attribution. Commercial use requires a separate commercial-training evidence line; `permission-granted` requires a separate grant reference; public-domain use must agree with the recorded licence. It rejects unresolved/conditional notes and anonymous reviewer placeholders.
- Training and fine-tuning entry points now call the fail-closed manifest validator before starting.
- Inference requires an existing `.pt` file; the LoeLM loader then validates the checkpoint structure. Dataset/review files are rejected by extension.
- Current candidate manifest validation result: **FAIL (zero records; do not train)**. The archived pre-audit manifest also fails the tightened review evidence requirements.
- No training was run and no LoeLM checkpoint was changed.

## Follow-up — first-party seed declaration (2026-12-19)

Joshua self-attested authorship of `loelm/corpora/basic_english_seed.txt` and granted permission to use this exact file for LoeLM training. The permission and attribution record is `loelm/corpora/BASIC_ENGLISH_SEED_RIGHTS.md`; the source SHA-256 is `3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af`. One document-level row was added to the active candidate manifest with author attribution to Joshua and `permission-granted` use. The existing manifest validator passes the one-row record.

This does **not** make the corpus training-ready. The document is 2,247 words, education-only, and from one source. The broader readiness checker fails for five missing categories and the two-source diversity floor. No training was started; no evaluation data or checkpoint was changed.

## Follow-up classification — additional project materials (2026-12-19)

- Project attribution: Adeloye Joshua Damilare identifies himself as LoeLM's founder and creator and author of his original contributions. This does not transfer authorship or licence rights in third-party materials.
- `loelm/corpora/basic_english_extension.txt` (SHA-256 `02e5bfe2c28a08a5805436258bdca4eb51c21f132b031fc601a17a196c65d377`): Joshua self-attested authorship and granted project-specific training permission for this exact file. The file itself is marked draft and requests review for accuracy/authorship; it is therefore **not included** in the active candidate manifest pending substantive content review. Permission is not treated as content approval.
- `loelm/corpora/basic_english_proposed_lessons_review.txt` and `loelm/corpora/five_categories_review_draft.txt`: assistant-prepared materials with no verified authorship or training permission. Classified **exclude from training**. They are not used to fill manifest categories or count as sources.
- No other local non-evaluation corpus files with verified document-level approval were found in this review. Evaluation data remains excluded and untouched.

At the time of this initial follow-up, the candidate still contained only the seed and readiness was false. The subsequent acquisition and build described below supersede that snapshot; the earlier seed and extension rights records remain scoped to their exact file hashes.

## Follow-up — pinned-source acquisition and experimental run (2026-12-19)

The existing pinned source inventory was reused and source licences were checked at the recorded GitHub revisions. The active manifest now contains 21 records across 17 distinct sources; all required categories are covered, all local candidate files match their recorded hashes, and structural readiness passes. The prepared corpus has 674,321 words (4,108,953 byte-token IDs including BOS/EOS). Category counts, document-level attribution/licences, and excluded/pending decisions are recorded in `CANDIDATE_CORPUS_BUILD.md`.

An isolated 5,000-step warm-start research candidate was trained from the unchanged v2 checkpoint. It is stored in `loelm/experimental_runs/` and marked `experimental_only=true`; no inference, production, or deployment authorization is granted. No frozen evaluation file or protected checkpoint was changed. Independent human evaluation remains required before deployment consideration.
