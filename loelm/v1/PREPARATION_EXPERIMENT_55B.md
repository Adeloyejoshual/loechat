# Milestone 55B — Merge-Adjacent Preparation Experiment (R3)

**Status: experiment only, default OFF.** Merge-adjacent grouping is an
opt-in preparation variant; the canonical standard preparation is unchanged
and remains the only prepared dataset. Experimental reports use the pipeline
name `LoeLM-V1-dataset-merge-adjacent-experiment`, which
`v1.prepared_inputs.verified_splits` rejects, so experimental output cannot
be consumed as training input. Thresholds are unchanged; groups never span
source files; splits remain assigned per source document. Decision record:
R1 (U+2060) DEFERRED — see `NORMALIZATION_POLICY.md`; R2 (blockquote) closed
as misdiagnosed in Milestone 55A, extractor unchanged. Reproduce with
`python loelm/v1/run_preparation_experiment_55b.py`.

## Pride and Prejudice — Jane Austen (1813)

Payload: 61 files, 2,043 paragraphs, 121,497 words. Standard fresh build matches the committed rebuild report: **True**.

| metric | standard (canonical) | merge-adjacent (experiment) |
| --- | --- | --- |
| records — train | 1,443 | 1,505 |
| records — validation | 187 | 194 |
| records — test | 22 | 22 |
| records — total | 1,652 | 1,721 |
| words — total | 117,954 | 121,478 |
| words/record — median | 48.0 | 47.0 |
| words/record — p90 | 142 | 140 |
| words/record — max | 2,476 | 2,476 |
| duplicate rejections (builder) | 0 | 0 groups |
| paragraphs recovered below filter | — | 388 (326 quote-starting, 3,524 words) |
| dropped tail paragraphs | — | 3 (19 words) |

Dialogue context: the filter alone rejects 391 payload paragraphs, 328 of them quote-starting. Paragraph accounting (merge): 2,043 of 2,043 accounted (reconciles: True). Leakage: builder checks passed / passed; standard recount cross-split hash overlap 0, duplicate records in output 0; merge provenance source documents in multiple splits 0, duplicate group hashes 0.

## Huckleberry Finn — Mark Twain (1884/85)

Payload: 43 files, 2,170 paragraphs, 110,034 words. Standard fresh build matches the committed rebuild report: **True**.

| metric | standard (canonical) | merge-adjacent (experiment) |
| --- | --- | --- |
| records — train | 1,147 | 1,302 |
| records — validation | 104 | 117 |
| records — test | 94 | 112 |
| records — total | 1,345 | 1,531 |
| words — total | 103,351 | 110,013 |
| words/record — median | 54.0 | 46.0 |
| words/record — p90 | 169 | 159 |
| words/record — max | 581 | 581 |
| duplicate rejections (builder) | 0 | 0 groups |
| paragraphs recovered below filter | — | 821 (680 quote-starting, 6,662 words) |
| dropped tail paragraphs | — | 4 (21 words) |

Dialogue context: the filter alone rejects 825 payload paragraphs, 681 of them quote-starting. Paragraph accounting (merge): 2,170 of 2,170 accounted (reconciles: True). Leakage: builder checks passed / passed; standard recount cross-split hash overlap 0, duplicate records in output 0; merge provenance source documents in multiple splits 0, duplicate group hashes 0.

## Combined

- Payload paragraphs: 4,213
- Records: standard 2,997 vs merge-adjacent 3,252
- Recovered below-filter paragraphs: 1,209 (1,006 quote-starting, 10,186 words); dropped tail: 7
- Median words/record: standard 50.0 vs merge-adjacent 47.0; max: 2,476 vs 2,476

## Interpretation

- Grouping recovers short dialogue **in context** without relaxing any
  threshold: every emitted group passes the canonical filter as joined text.
- Word totals are essentially preserved (only dropped tails and duplicate
  groups differ); what changes is record segmentation, hence length
  distribution and per-record token-boundary contexts.
- Split integrity is unchanged by construction (file-level assignment) and
  verified by builder checks plus the provenance recount above.
- Recommendation: keep merge-adjacent default-OFF. Revisit only with an
  explicit human decision, ideally alongside any future R1 generation.

Scope confirmations: no training; no tokenizer fitting; thresholds unchanged;
canonical preparation not replaced; no corpus records modified; experiment is
not the default. Protected checkpoints, frozen evaluation, and the controls
fixture are untouched.
