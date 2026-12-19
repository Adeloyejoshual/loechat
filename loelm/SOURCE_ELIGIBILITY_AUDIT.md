# Source eligibility audit — 2026-12-19

## Scope and preservation

- The repository's original OpenStax queue, `source_review_queues/openstax_precalculus_review.csv`, remains unchanged. Its 12 chapter rows remain `pending-human-review`; no chapter text was fetched.
- The Lin Says review queue's 36 old `approved` statuses were moved to `pending-human-review` with an audit-hold note; its original rows are preserved verbatim at `audit_archive/lin_says_dialogue_pilot_pre_eligibility_audit.csv`.
- The OpenStax review CSV pasted into chat was assessed as a separate submitted export. It was not substituted for or written over the repository queue. Its `approved` labels do not override its unresolved notes.
- The 35-row candidate manifest as found at audit start is preserved verbatim at `audit_archive/data_sources_en_candidate_pre_eligibility_audit.csv`.
- The active `data_sources_en_candidate.csv` now has its original header and zero rows. No sources currently meet the tightened documented-evidence gate. No checkpoint was edited, and no training was run.

## Counts

- Eligible training sources: **0**.
- Pending/ineligible source records: **48 distinct queue records** (36 Lin Says records plus 12 OpenStax chapters). These are not adjudicated as irredeemably rejected; they are withheld pending evidence and/or source-content checks.
- OpenStax rows in the submitted chat export marked `approved`: 12, but **0 are eligible**.
- Original candidate-manifest records archived: 35; none passed the new evidence check. The prepared text files are absent from this checkout, so their content hashes cannot currently be verified against local payloads.

## Lin Says candidate-manifest blockers (35 records)

The Lin Says review queue has 36 rows; 35 were in the previous candidate manifest and are archived, while the base `checking-in-at-a-hotel` row remains outside it because the recorded prepared-text SHA-256 did not match. All 36 remain ineligible at this time because:

1. `rights_reviewed_by` is the placeholder `Human reviewer via Arena (name not provided)`, not an individually identifiable reviewer.
2. The pinned review queue's declared licence explicitly says `source-declared; pending human verification`; the candidate rows do not contain a per-document license-evidence URL and verification statement.
3. Review notes do not provide the structured per-document evidence required for license scope, complete-content review, third-party rights, attribution verification, and (for `commercial`) commercial-training permission.
4. The 35 corresponding prepared `.txt` payloads are absent from `loelm/data/` in this checkout. The repository status report also says they must be reconstructed and hash-verified before use.
5. The base `checking-in-at-a-hotel` prepared text has a known SHA-256 mismatch against its manifest and must remain excluded until resolved from the pinned source.
6. The slice is one source and one category only; that remains a corpus-balance blocker even if the rights and text checks are later completed.

## OpenStax issues in the submitted export (12 records)

All 12 notes make approval conditional or describe outstanding checks. Thus every submitted `approved` status conflicts with the notes and must be treated as pending/ineligible.

| Document | Unresolved issues from submitted notes |
|---|---|
| `m49334` | No separate permission grant is documented; `permission-granted` is unsupported. Exact chapter-level licence is still conditional. Preserve CC BY attribution if verified. |
| `m49335` | Chapter-level licence and embedded/third-party media rights remain unverified; notes say verify before use. |
| `m49337` | Exact chapter licence and third-party material rights are unverified; notes say this is not final clearance. |
| `m49346` | `public-domain` conflicts with the CC BY declaration and notes. Chapter-level licence, image/figure rights, and attribution remain unresolved. |
| `m49347` | `public-domain` conflicts with the CC BY declaration and notes. XML is incomplete; chapter licence and embedded figure/image rights remain unresolved. |
| `m49348` | `public-domain` conflicts with the CC BY declaration and notes. Chapter licence and third-party photo/reference rights, including the credited Lincoln Memorial image, remain unresolved. |
| `m49349` | `public-domain` conflicts with the CC BY declaration and notes. XML is incomplete; chapter licence and image permissions remain unresolved. |
| `m49351` | `public-domain` conflicts with the CC BY declaration and notes. XML ends during applied problems; chapter licence and embedded-media rights remain unresolved. |
| `m49352` | `public-domain` conflicts with the CC BY declaration and notes. XML is incomplete; chapter licence and named embedded image rights remain unresolved. |
| `m49353` | `public-domain` conflicts with the CC BY declaration and notes. XML is incomplete; chapter licence and image rights remain unresolved; notes flag a content wording issue. |
| `m49369` | `public-domain` conflicts with the CC BY declaration and notes. Only an introduction was supplied; exact chapter licence and the credited photo's rights remain unresolved. |
| `m49402` | `public-domain` conflicts with the CC BY declaration and notes. XML is incomplete; exact chapter licence and four embedded figure rights remain unresolved. |

Nine submitted rows incorrectly use `public-domain` despite their own notes: `m49346`, `m49347`, `m49348`, `m49349`, `m49351`, `m49352`, `m49353`, `m49369`, and `m49402`. Two rows (`m49334`, `m49335`) say `permission-granted` without documenting a separate grant. Review dates of 2026-12-20 in the submitted export are future-dated relative to this audit date and are not accepted as review evidence.

## Validator and checkpoint status

- The evidence URL checks are structural: they require HTTPS evidence references recorded in the source-level notes, but do not independently adjudicate legal meaning or fetch/verify the external pages. Human review remains mandatory.
- The manifest validator now requires explicit per-document evidence lines for licence scope, content completeness, third-party rights, and attribution. Commercial use requires a separate commercial-training evidence line; `permission-granted` requires a separate grant reference; public-domain use must agree with the recorded licence. It rejects unresolved/conditional notes and anonymous reviewer placeholders.
- OpenStax preparation runs the same rights-evidence checks before fetching any source content.
- Training and fine-tuning entry points now call the fail-closed manifest validator before starting.
- Inference requires an existing `.pt` file; the LoeLM loader then validates the checkpoint structure. Dataset/review files are rejected by extension.
- Current candidate manifest validation result: **FAIL (zero records; do not train)**. The archived pre-audit manifest also fails the tightened review evidence requirements.
- No training was run and no LoeLM checkpoint was changed.
