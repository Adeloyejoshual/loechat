# English corpus build status (2026-12-19)

## Current candidate status

`data_sources_en_candidate.csv` is intentionally header-only after the eligibility audit. The previous 35-row Lin Says manifest is preserved verbatim at `audit_archive/data_sources_en_candidate_pre_eligibility_audit.csv`; none of those rows has passed the strengthened document-level evidence validator. The 35 prepared text payloads are absent from this checkout, and the previous reviewer field is not individually identifiable. The old 35-document snapshot contained about 2,878 whitespace-delimited words, far too little to train a useful base model. See `SOURCE_ELIGIBILITY_AUDIT.md` for row-level blockers.

The original Lin Says source-specific queue has 36 records. `checking-in-at-a-hotel` is not in the archived 35-row candidate because its prepared aggregate SHA-256 did not match the source record's expected hash. Its original queue row remains preserved and must not be used until the mismatch is resolved from the pinned source.

The strengthened validator intentionally rejects the archived candidate because it lacks explicit, source-specific rights and completeness evidence. The active manifest is empty, and training is blocked. The required six-category coverage, source diversity, reviewed instructional material, and natural multi-turn dialogue are all still absent. `merge_english_manifests.py` continues to verify only already prepared/hash-verified inputs; it does not establish rights clearance.

## Evaluation-set status

The existing four core evaluation files already meet the plan's initial count target: 30 language-quality cases, 30 multi-turn conversation cases, 30 factuality cases, and 30 safety cases. The separate greetings diagnostic has 20 cases. These are internally prepared review-only pilot prompts, not independently validated benchmarks; independent human content/coverage review remains outstanding. The evaluation files must remain out of training and tokenizer fitting.

## Rights-review blockers / next actions

1. Complete human document-level rights, attribution, suitability, and intended-use review for relevant existing queues—especially the 12 OpenStax chapters and the 24 SENSUS metadata records. Keep every unresolved item excluded.
2. Review the metadata-only Taskmaster TM-2 file queue (`source_review_queues/taskmaster_tm2_file_review.csv`) and EmpatheticDialogues archive queue (`source_review_queues/empathetic_dialogues_file_review.csv`). Their dataset-level CC BY 4.0 statements do not approve acquisition or training. If you authorize an exact release for inspection, the subsequent record-level review remains required.
3. Find and review further individually identified sources to cover general English, education, science/technology, history/general knowledge, and question-answer content. Use source/document caps and compute category token shares before tokenizer training.
4. Resolve or exclude the one Lin Says hash discrepancy. Rebuild exact prepared documents, validate hashes and attribution, then prepare document-disjoint splits and a reproducible corpus SHA-256.
5. Have at least two independent reviewers assess and freeze the 30-per-category evaluation pilots before they are treated as validated tests. Keep v2 and its weights unchanged.
6. Only when the complete corpus and evaluations satisfy the gates, train a separate candidate and record data SHA-256, source manifest, learning rate, best validation loss, and best checkpoint step. Compare with v2 on identical prompts/settings and use at least two blind reviewers. No training has been started.
