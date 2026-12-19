# English classics candidate experiment

**Status: research candidate only; not a professional assistant and not deployed.**

## Data and rights notes

The corpus is a pinned snapshot of [`tideswellgroup/multilingual-classics-markdown`](https://github.com/tideswellgroup/multilingual-classics-markdown), revision `9b46e42725b2a7409d057eed93498682a3801099`. The repository dedicates its contributed collection to CC0 1.0 and identifies the included works as public domain in the United States. Its own license notes that CC0 cannot waive rights to underlying works that it does not hold. Verify each work and edition for every target jurisdiction before commercial use or redistribution; this experiment's provenance is not legal clearance.

`loelm.prepare_classics` preserves the selected work, author, locale, publication year, source path, and split in `corpus_report.json`. It uses modern English locale books and holds out the complete *Anne of Green Gables* text from training. The corpus is literary and historically dated, not a representative or instruction-following dataset.

## Run configuration

- Initialized from random weights; this was **not** a continuation of the prior 500-step checkpoint.
- Training corpus: 13 English books, 2,514,029 UTF-8 byte tokens for training and 279,337 for the trainer's internal chronological validation split.
- Separate test set: the held-out complete *Anne of Green Gables* book, 573,459 next-token targets after normalization.
- Model: 96-dimensional embeddings, 4 attention heads, 3 Transformer layers, 128-token context; 372,864 trainable parameters.
- First run: CPU, seed 43, batch size 4, 2,000 optimizer steps; best validation-loss checkpoint selected.
- Continuation: warm-started from the 2,000-step best weights, reset AdamW optimizer state, then trained 3,000 additional steps on the same corpus (seed 44; evaluation every 100 steps over 20 batches). The start checkpoint was evaluated and retained as best if later validation loss rose.

The old local baseline checkpoint had 124,864 parameters and metadata for a 500-step run, but its original training text is unavailable. It is therefore a useful reference on the held-out work, not a controlled comparison: both training data and model size differ.

## Results

Scoring every target token in the held-out book (not just the trainer's validation section):

| Checkpoint | Parameters | Loss | Perplexity |
| --- | ---: | ---: | ---: |
| Previous local checkpoint | 124,864 | 2.8661 | 17.57 |
| Candidate after 2,000 steps | 372,864 | 2.3673 | 10.67 |
| Continued candidate after 5,000 total steps | 372,864 | 2.0432 | 7.72 |

The continued candidate lowers held-out literary loss from 2.3673 to 2.0432 (perplexity 10.67 to 7.72) after 3,000 more steps. That is an improvement on this held-out literary work, not evidence of better conversational ability, factuality, safety, or generalization. The 100-token sample prompted with “Anne said” is still garbled (for example, “Anne said gak wids on the gren!”). Training longer on this narrow corpus is likely to overfit and will not create instruction-following ability. This byte-token model is not professional or suitable for production chat and must not replace the current deployment.

## Locally trained BPE-tokenizer experiment

To reduce the byte tokenizer's context waste, a byte-level BPE vocabulary was trained from scratch on the **training split only**, with no pretrained vocabulary. The 2,048-token vocabulary represented the training corpus in 844,125 train tokens plus 93,792 validation tokens, versus 2,514,029 and 279,337 byte tokens respectively (about 66% fewer tokens). The held-out book was not used to build the vocabulary. The matching model was initialized from scratch with 544,608 parameters and trained for 3,000 CPU steps.

On the full held-out book, this tokenizer/model scored loss 5.0405 and perplexity 154.55 over 193,509 BPE targets. These numbers are **not comparable** to byte-token perplexity because the token vocabularies differ. A sample began “Anne said, Sour to the ks / An’ he we am the sea”; it is still incoherent and does not reason or reliably answer chat questions. This is a tokenizer-efficiency experiment, not a capability milestone.

The exact run is reproducible with the `LoeLM English BPE and instruction pilot` workflow. Its model checkpoint bundles the tokenizer definition so inference/evaluation use matching IDs.

## First-party instruction-tuning experiments

To test local supervised fine-tuning without external APIs, a deterministic generator creates arithmetic examples with short worked checks and 20 first-party conversational examples. The fine-tuner masks prompt tokens so loss is applied only to assistant responses.

The first pilot used 3,200 arithmetic training examples, 400 validation examples, four held-out conversational prompts, and 400 separate arithmetic test examples. It warm-started the BPE model for 1,000 steps; assistant-target validation loss fell from 5.59 to 0.84, but exact-result accuracy was only 0.75% on the held-out arithmetic questions. It answered all four held-out chat prompts with arithmetic fragments.

The next data expansion covers **all supported two-digit addition, non-negative subtraction, multiplication, and exact-division facts**, split by arithmetic fact into 27,406 training, 3,425 validation, and 3,427 test examples. Prompt wording is varied across templates; four conversational prompts remain held out. The same 544,608-parameter BPE model was fine-tuned for 3,000 steps (batch 16) with assistant-only loss. Validation loss fell from 5.62 to 0.70.

That lower validation loss again did **not** produce reliable reasoning: exact-result accuracy was **0.82% (28/3,427)** on the unseen arithmetic facts. All four held-out chat prompts still produced arithmetic fragments instead of useful responses.

A task-balance ablation then reserved 12.5% of each fine-tuning batch for the 20 dialogue examples, keeping the same base checkpoint, arithmetic data, and 3,000 steps. Dialogue samples shifted toward greeting-like phrases, but remained awkward or contradictory (for example, answering “Can I trust every answer?” with “Yes. I can make mistakes.”). Arithmetic accuracy fell to **0.50% (17/3,427)**. Validation loss was 0.72, also failing to predict test behavior.

Both fine-tuned checkpoints are failed capability candidates and must not be used for chat. The model's number behavior and limited capacity remain the bottleneck; adjusting the dialogue sampling ratio trades one weak behavior for another. Further repetition of this setup is not justified without a better representation/model and stronger evaluation.

See `loelm/evaluation/PRELIMINARY_FAILURE_ANALYSIS.md` for a provisional, explicitly non-human output audit of the two tracked byte-token checkpoints across the four separate review categories.

## Reproduce

The `loelm-classics-candidate.yml` GitHub Actions workflow fetches the pinned source snapshot, builds the train/test split, trains the candidate, evaluates the full separate test text, and uploads a 30-day workflow artifact containing the checkpoint and reports. The checkpoint is intentionally not committed to Git; local data and model outputs are ignored by `.gitignore`.

For a professional assistant, this is only a small baseline. The next quality gates are a much larger, diverse, legally reviewed modern-English corpus; instruction/dialogue data with an explicit licensing audit; repeatable held-out conversational and safety evaluations; and substantially more training compute. Do not promote a candidate based on literary perplexity alone.

---

# LoeLM English BPE size experiment

**Status:** exploratory research result, not a capable general-purpose assistant.

## Data and reproducibility

Prepared a clean paragraph-level train/test split from the pinned CC0 collection `tideswellgroup/multilingual-classics-markdown` at revision `9b46e42725b2a7409d057eed93498682a3801099`. Preparation retained 11,696 training paragraphs from 13 books (2,752,829 characters; 2,793,364 bytes) and reserved a separate 1,824-paragraph test split from one held-out book (558,488 characters). It removed 125 duplicate training paragraphs and 3 test duplicates. The source metadata notes that the collection's CC0 declaration does not waive rights it may not hold, and the rights of underlying editions must be checked per jurisdiction.

A 2,048-entry BPE tokenizer was trained on the training text only (minimum frequency 2). A sample of 67 UTF-8 bytes encoded to 38 tokens (0.567 tokens per byte). The corpus is small and consists of classic literature, not modern conversational or instructional text; it does not meet the intended diversity/scale for assistant training.

## Controlled size comparison

Both models were initialized from scratch and trained on the same corpus/tokenizer, CPU, 4,000 steps, batch size 4, sequence length 128, evaluation every 200 steps (20 batches), and seed 61.

| Model | Parameters | Best validation loss | Best step | Final train loss | Final validation loss |
|---|---:|---:|---:|---:|---:|
| Small control (96 dim, 4 heads, 3 layers) | 544,608 | 4.8845 | 3,800 | 4.6954 | 4.8876 |
| Larger (128 dim, 8 heads, 4 layers) | 1,071,872 | 4.7794 | 4,000 | 4.7106 | 4.7794 |

The larger configuration has lower reported validation loss in this one run, but the difference is modest and this is not an isolated-seed result. Neither run shows obvious late-step train/validation divergence; evaluation is a noisy sampled estimate. Checkpoints are generated artifacts and are intentionally not tracked in Git.

## Real-prompt smoke test

Ran the 20 first-party prompts in `real_prompt_benchmark.jsonl` with greedy decoding (`top_k=1`, maximum 50 new tokens). Both checkpoints passed **0/20** simple automatic checks (0%). Outputs included repeated fragments and malformed words; neither demonstrates coherent assistant behavior. The checks are intentionally rudimentary, and this score is not a comprehensive human evaluation, but the generated examples confirm that these models are not suitable for deployment or professional use.

## Interpretation and next experiment

A modest loss improvement from doubling parameter count does not establish improved reasoning or conversational quality. The immediate bottleneck is the narrow, literary-only dataset and absence of relevant instruction/dialogue examples. Next work should curate a substantially larger and more varied English corpus with defensible rights/provenance, keep a truly held-out validation/test set, expand the prompt benchmark with human-reviewed criteria, and compare multiple seeds before making capability claims. Do not treat longer training or parameter count alone as progress.

## Reproduction

The pinned source revision and preparation/tokenizer commands are recorded in `.github/workflows/loelm-classics-candidate.yml`. Training uses `python -m loelm.train` with the dimensions, seed, steps, and evaluation arguments listed above. Local files are under ignored `loelm/data/` and `loelm/checkpoints/` directories.
## Latest candidate workflow run (2026-12-19)

The `loelm-classics-candidate.yml` workflow steps were executed locally in order using the current 13-book train / one-book held-out corpus. This avoids treating an unavailable GitHub Actions run as if it had run; the workflow itself was not dispatched on GitHub. The regenerated tokenizer retained a 2,048-entry vocabulary and encoded the 67-byte sample in 38 tokens. The scratch 544,608-parameter model trained for 3,000 steps (seed 51); best sampled validation loss was **4.9973** at step 3,000. Full held-out-book evaluation measured loss **5.0017**, perplexity **148.66** across 193,533 BPE targets. A generated literary continuation contained malformed, repetitive text.

The workflow's first-party synthetic instruction stage used 27,433 training examples and 3,425 validation examples. After 3,000 fine-tuning steps (seed 8104), assistant-target validation loss reached **0.7006**, but exact arithmetic accuracy was only **31/3,427 (0.90%)** on held-out facts. Lower answer-target loss did not translate into reliable performance.

I also ran the separate 20-prompt real-prompt benchmark on the actual saved checkpoints. The base checkpoint passed **0/20** automatic smoke checks. The instruction checkpoint passed **4/20**: greeting **2/2**, general conversation **1/2**, definition **1/1**, and **0** on uncertainty, arithmetic, word problems, logic, and the remaining tasks. The greeting outputs were mixed: “I'm ready to help. What would you like to work on?” was appropriate, while “Hello! What would you like to hear from you like to work on?” was malformed. The emotional-support prompt received only “Yes.” These keyword checks are not a meaningful human conversation evaluation, but they clearly do not meet a deployment threshold. Neither checkpoint should be deployed.

BPE loading was additionally exercised end-to-end in a new unit test: a locally trained tokenizer is embedded in a complete LoeLM checkpoint, restored with `LoeLM.from_checkpoint` and `tokenizer_from_checkpoint`, and used for forward logits and generation. This verifies checkpoint/tokenizer compatibility, not generation quality.

For future reproducibility, pretraining/fine-tuning checkpoints now record raw data and source-manifest SHA-256 hashes, code revision when available, learning rate, complete run settings, initial/base checkpoint hash, best validation loss, and best checkpoint step. Training entry points refuse to overwrite an existing checkpoint. The legacy classics pilot workflow is disabled by default, and the English v2 improvement workflow is gated on dataset/test readiness, warm-starts from v2 to a separate `loelm-en-v2-improved.pt`, and uploads artifacts without changing inference or pushing to `main`. The improved-English source manifest does not yet exist, so do not dispatch that workflow.

The incoming `main` v2 checkpoint was also run against the same 20-prompt smoke set before integrating it: it passed **0/20**, including **0/2** greetings and **0/2** general-conversation prompts. Representative generations repeated “and the the the…” fragments. Its lower literary-text perplexity therefore does not establish conversation ability. It must not be treated as deployment-ready.

Four independent human-review pilot sets (language quality, conversation, factuality, safety; 10 prompts each) were added under `loelm/evaluation/` and marked review-only. The training entry points reject paths inside this frozen evaluation directory. The `loelm-en-first` and `loelm-en-v2` checkpoint outputs were run on these sets, then combined into two shuffled 80-item reviewer batches under ignored `loelm/reviewer_batches/reviewer-1.csv` and `reviewer-2.csv`. Matching answer-key mappings are in the separate ignored `loelm/private_review_keys/` directory (POSIX directory/file modes 0700/0600). `loelm.analyze_blind_ratings` is ready to validate and analyze returned submissions only after ratings are locked. **No human ratings have been collected yet**, and ten cases per category are only a pilot, not enough to pass the milestone. Do not expose the private answer keys to reviewers before their ratings are locked.
