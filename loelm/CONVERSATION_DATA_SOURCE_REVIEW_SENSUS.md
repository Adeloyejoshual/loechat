# Small supervised-tutoring source review: SENSUS SFT v1.1

**Status: candidate supplemental dataset; 24 rows queued for human review, none approved. Not a general-English corpus.**

## Evidence inspected

- Repository: <https://github.com/lorm-labs/sensus-bench-1.0>
- Pinned repository revision: `81b7410668262fdb35f41ce1f0d471d029450287`
- Source split: `training/train.jsonl` only. Exact source SHA-256: `901bb013950c832c471fc2f9d3eaf9c912f6084b5655d9a3a4cbd29c472509e4` (matches the pinned training README and manifest).
- The training documentation identifies 1,015 English, synthetic tutoring conversations and declares CC BY 4.0; it says the conversations contain no individual student records. Top-level NOTICE names Lorm Labs, Inc. as copyright holder for SENSUS Bench 1.0 and says the training data is CC BY 4.0. Human review must still confirm licensing authority, exact folder-level terms, attribution, and intended use.
- Coverage is specifically grade 4 fractions and grade 5 place-value/decimal operations. This is not spontaneous dialogue, greeting data, broad English, or a general source for facts.
- The evaluation split in this same repository is intentionally not acquired, inspected, queued, or eligible for training. Its own README says the cases are public, so it would not provide a hidden independent test for LoeChat.

## Bounded review subset

`loelm/source_review_queues/sensus_math_tutor_review.csv` contains 24 deterministic records, two from each of the 12 curriculum standards. Each row records the pinned release, file hash, exact JSONL record hash, training-only provenance, and a pending review decision. The queue is metadata-only; source text was not saved in the workspace.

If approved, this could be only a small, explicitly labeled synthetic supervised-fine-tuning supplement **after** broad English pretraining and real conversational/instruction data are established. Do not treat it as the corpus that will teach LoeChat English, and do not promote its public evaluation set into training.

## Required human review and current gate

For every queued record, inspect only that training record and verify its target math explanation, privacy/suitability, exact record/source provenance, CC BY 4.0 grant and attribution, and compatibility with the intended training/checkpoint use. Record reviewer, date, reviewed licence, permitted use, attribution, and reasons; exclude any unclear or incorrect record. The candidate manifest remains absent, all rows remain pending, and no training has started.
