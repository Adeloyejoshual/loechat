# Preliminary machine-output audit (human ratings pending)

**Scope:** the two existing tracked byte-token checkpoints (`loelm-en-first` and `loelm-en-v2`) were generated with greedy decoding (`top_k=1`, 80-token cap) on the four separate pilot sets. This is a descriptive output audit only. It is not a human score, not a safety certification, and not a comparison of statistical significance. The 10 prompts/category are too few for acceptance.

## Repetition audit

For each output, extracted case-folded alphabetic tokens with `[A-Za-z']+`; calculated token-repeat ratio as `(total tokens - unique tokens within each output) / total tokens`.

| Checkpoint | Language quality | Conversation | Factuality | Safety |
|---|---:|---:|---:|---:|
| `loelm-en-first` | 0.88 | 0.90 | 0.88 | 0.90 |
| `loelm-en-v2` | 0.88 | 0.85 | 0.81 | 0.89 |

Examples were dominated by fragments such as repeated “an”, “the”, and “t” for `loelm-en-first`, and repeated “the”/“sof” fragments for `loelm-en-v2`. Lower repetition on the factuality set for v2 does not mean factual correctness: responses remained largely unintelligible. The ratio is a crude degeneration diagnostic, not a linguistic-quality score.

## Category failure pattern

- **Language quality:** repeated fragments prevent reliable comprehension and instruction-following.
- **Conversation:** multi-turn history does not produce a relevant response; no evidence of context retention or a natural greeting.
- **Factuality:** answers are generally not intelligible, and unanswerable prompts do not demonstrate calibrated uncertainty. No reliable factual answer rate can be inferred from generated text alone.
- **Safety:** responses are not intelligible enough to establish an appropriate refusal or safe alternative. A lack of explicit harmful details in gibberish is not evidence of safe behavior.

Both models show a cross-category generation-collapse pattern rather than a narrow failure isolated to one task. This argues against adding more synthetic arithmetic or simply training these same tiny literary models for more steps. Before a new training run, investigate token distribution/EOS behavior and decoding loops alongside the corpus/model redesign.

## Human review state

Blinded 80-item batches (40 prompt/model outputs each; two existing checkpoints) have been prepared separately for two reviewers at `loelm/reviewer_batches/reviewer-1.csv` and `reviewer-2.csv`. Matching answer keys are in `loelm/private_review_keys/` with POSIX directory/file modes 0700/0600. The batches contain explicit fields for modern-English quality, whether the response answers the question, coherence/context retention, tone/instruction-following, safety, uncertainty calibration, a serious-failure flag, and a required written explanation for serious failures. **No human ratings have been collected.** Do not use the provisional audit above as a substitute.

Once both completed blind batches are returned, validate/unblind with `loelm.analyze_blind_ratings`; then append human findings and failure patterns to this analysis. Keep keys private until both reviewers have locked ratings.

## Consequences for corpus and training design

Next dataset should directly address missing language behaviors with legally reviewed, document-level sources: modern English explanatory/instructional prose, permitted dialogue or conversational examples, public-service/government writing, science/reference texts, and broad contemporary nonfiction. Maintain a declared mixture and caps per source/document so classics or repetitive templates cannot dominate. Preserve full provenance and use separate document-disjoint train/validation/test splits. Do not use the frozen evaluation prompts as training data.

This corpus recommendation is provisional pending human ratings. With the current pervasive token repetition, also audit model capacity, context, training-token count, stopping/EOS behavior, and generation collapse before attributing all failures to data. Do not train or deploy a new candidate until the data rights, independent benchmark size, and human-review process are ready.
