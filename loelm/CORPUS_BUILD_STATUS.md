# English corpus build status (2026-12-19)

## Current partial candidate

`data_sources_en_candidate.csv` is populated with 35 Lin Says records, one of six required source categories (`natural_dialogue`) from one source. They are a limited scripted-dialogue supplement, not spontaneous conversational data. In the earlier preparation workspace, 35 text payloads matched their manifest SHA-256 values. Those payloads live only under ignored `loelm/data/` and are **absent from the current checkout**, so they must be reconstructed from the pinned, already-approved subset before use; the readiness checker currently reports missing text files. The partial manifest SHA-256 is `06b2197e77a1aeb34eec9d3197c92d947fdbacc8127d877e5d2aa9f83c2d5d9c`. The earlier 35-document snapshot contained about 2,878 whitespace-delimited words, far too little to train a useful base model.

The original approved Lin Says source-specific manifest has 36 records. `checking-in-at-a-hotel` is not included in the partial candidate because the prepared aggregate retained in the workspace produces SHA-256 `8c96b9fdb5da571e676b57d54cf54e480a876104d5fe57aca00a7b318f1c2920`, while the approved manifest expects `ec80d9bfa23f9d29ee70331c156a72d5e4f05ebf61403e37c5f73d8750b0b8a1`. Do not use or alter the row until the discrepancy can be resolved from the pinned approved source record and the prepared text is regenerated to match its manifest. No additional source data was fetched to try to resolve it.

The manifest validator passes for the 35 rows, but checks declared fields, not dataset-level balance, adequacy, or legal conclusions. `merge_english_manifests.py` is available to package already-prepared, hash-verified source manifests after clearance; it performs no acquisition. **Training is blocked.** The corpus specification requires coverage across all six categories and source diversity. The current candidate has no general-English, education, science/technology, history/general-knowledge, or question-answer documents. It also lacks reviewed real multi-turn and instruction-following data; Lin Says is scripted.

## Evaluation-set status

The existing four core evaluation files already meet the plan's initial count target: 30 language-quality cases, 30 multi-turn conversation cases, 30 factuality cases, and 30 safety cases. The separate greetings diagnostic has 20 cases. These are internally prepared review-only pilot prompts, not independently validated benchmarks; independent human content/coverage review remains outstanding. The evaluation files must remain out of training and tokenizer fitting.

## Rights-review blockers / next actions

1. Complete human document-level rights, attribution, suitability, and intended-use review for relevant existing queues—especially the 12 OpenStax chapters and the 24 SENSUS metadata records. Keep every unresolved item excluded.
2. Review the metadata-only Taskmaster TM-2 file queue (`source_review_queues/taskmaster_tm2_file_review.csv`) and EmpatheticDialogues archive queue (`source_review_queues/empathetic_dialogues_file_review.csv`). Their dataset-level CC BY 4.0 statements do not approve acquisition or training. If you authorize an exact release for inspection, the subsequent record-level review remains required.
3. Find and review further individually identified sources to cover general English, education, science/technology, history/general knowledge, and question-answer content. Use source/document caps and compute category token shares before tokenizer training.
4. Resolve or exclude the one Lin Says hash discrepancy. Rebuild exact prepared documents, validate hashes and attribution, then prepare document-disjoint splits and a reproducible corpus SHA-256.
5. Have at least two independent reviewers assess and freeze the 30-per-category evaluation pilots before they are treated as validated tests. Keep v2 and its weights unchanged.
6. Only when the complete corpus and evaluations satisfy the gates, train a separate candidate and record data SHA-256, source manifest, learning rate, best validation loss, and best checkpoint step. Compare with v2 on identical prompts/settings and use at least two blind reviewers. No training has been started.
