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

Both early fine-tuned checkpoints were failed capability candidates. The model's number behavior (BPE merging multi-digit numbers, answer-first non-causal responses), tiny 20-example dialogue set, dropout during exact arithmetic, and limited capacity were the bottlenecks.

## Digit-split BPE + causal worked-first scratchpad + expanded dialogue (1.07M params)

To raise the genuine good response rate without external APIs or pretrained weights, we made five principled changes on the same pinned classics corpus and exhaustive 80/10/10 fact-level arithmetic splits:

1. **Digit-split BPE (`--split-digits`)** — keeps BPE compression on English words while splitting every ASCII digit `0`–`9` into its own token (`vocab_size=2048`, trained strictly on `loelm/data/classics/training.txt`).
2. **Causal worked-first scratchpad (`--arithmetic-format worked_first`)** — computes ones → tens → hundreds (or long-division steps for `/`) before printing `Answer: N.` at the end. `evaluate_instruction.py` strictly extracts the final `Answer:` integer and ignores intermediate scratchpad equations.
3. **Larger compact model + LR schedule** — 4 layers, 4 heads, 128-dim embeddings, 128-token context (`1,071,872` parameters), AdamW decay/no-decay parameter groups, linear warmup, and cosine LR decay. Classics pretraining (1,500 steps, batch 8, seed 51) reached held-out *Anne of Green Gables* loss `5.0514` (perplexity `156.24` over `193,498` tokens).
4. **Expanded first-party dialogue (`--dialogue-set expanded`)** — 306 unique training pairs (218 in `v1`/`v2`, expanded to 306 in `v3` without touching frozen validation/test splits), 20 held-out validation pairs, and 40 held-out test pairs across 10 categories (zero normalized overlap verified by unit tests). Frozen split SHA-256 hashes: `validation.jsonl` `96c7aa39120d381b86d58918843e5a5ca227f1dbd9e68b14b452ac9b929d3a6e`, `test.jsonl` `b037015ecb6f81db95da0a0a56ecfb15b8ebca182a975a03e8f8387c46641334`.
5. **Pre-tokenized dynamic batch padding + curriculum** — `dropout=0.0` during exact arithmetic SFT, operation weighting toward harder `*` and `/`, standard token-level loss (dropping `--equal-example-weight` after `v3` showed short-reply gradient spikes hurt stability), and `--save-last` so checkpoints are not discarded when `arith` loss keeps improving past a noisy 20-sample `conv` validation plateau.

### Held-out progression

Stratified 400-fact arithmetic test subset (`100` each of `+`, `-`, `*`, `/`) plus all 40 held-out conversation prompts (tightened automated rubric; `v1` re-scored under the same tightened rubric; prior baseline scored on all 3,427 facts and 4 pilot prompts):

| Checkpoint | Arith (`+`) | Arith (`-`) | Arith (`*`) | Arith (`/`) | Arith Overall | Conv Rubric (proxy) | No Arith Leak | Balanced Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prior baseline (`answer_first`, 545K) | — | — | — | — | 0.82% (28/3,427) | 0/4 pilot | — | — |
| `sft-v1` (step 4,000, `conv=37.5%`, `dropout=0.05`) | 10% | 10% | 0% | 1% | 5.25% (21/400) | 18/40 (45.0%) | 97.5% | 25.13% |
| `sft-v2` (step 6,750, `conv=10%`, `dropout=0.0`) | 100% | 100% | 55% | 9% | 66.00% (264/400) | 13/40 (32.5%) | 90.0% | 49.25% |
| `sft-v3` (step 7,500, `equal_ex_wt`, `conv=30%`) | 92% | 83% | 33% | 5% | 53.25% (213/400) | 19/40 (47.5%) | 95.0% | 50.37% |
| `sft-v4-arith` (step 9,500, `conv=0%`, math-only) | 100% | 100% | 94% | 14% | 77.00% (308/400) | 0/40 (0.0%) | 35.0% | 38.50% |
| `sft-v5-joint` (step 10,100, `conv=50%`) | 96% | 98% | 65% | 11% | 67.50% (270/400) | 16/40 (40.0%) | 90.0% | 53.75% |
| **`sft-v6-last`** (step 13,000, `conv=45%`) | **100%** | **100%** | **94%** | **32%** | **81.50% (326/400)** | **21/40 (52.5%)** | **100.0%** | **67.00%** |
| **`sft-v7-last`** (step 15,000, `conv=35%`, `/:6`) | **100%** | **100%** | **96%** | **36%** | **83.00% (332/400)** | 19/40 (47.5%) | 92.5% | 65.25% |

### Full zero-sampling-noise test evaluation of `sft-v6-last`

Evaluating `loelm-en-bpe-digits-sft-v6-last.pt` on **every** held-out test example (`3,427` unseen two-digit arithmetic facts + `40` unseen conversation prompts, `max_new_tokens=120`, greedy decoding):

- **Exact arithmetic accuracy: `2,672 / 3,427` (`77.97%`)** — up from `28 / 3,427` (`0.82%`), a **95×** improvement:
  - Addition (`+`): `1,000 / 1,000` (`100.00%`)
  - Subtraction (`-`): `503 / 505` (`99.60%`)
  - Multiplication (`*`): `876 / 961` (`91.16%`)
  - Division (`/`): `293 / 961` (`30.49%`)
- **Held-out conversation (automated tightened rubric, proxy only): `21 / 40` (`52.5%`)**, `40 / 40` (`100.0%`) non-empty, `40 / 40` (`100.0%`) zero arithmetic scratchpad leakage, and **`2 / 4`** on the original pilot prompts (`"Hi there!"` and `"How's it going?"` clean and natural; `"Can I trust every answer?"` still answered `"Yes. I can make mistakes..."`).
- **Balanced good response rate (`0.5 * arith + 0.5 * conv_rubric`): `65.23%`**.

### Honest manual review of conversation outputs

Automated rubric checks are proxy metrics, not human judgment. Inspecting all 40 generated chat responses from `sft-v6-last` directly:

- Roughly **12 / 40** (`~30%`) are genuinely clean, coherent, helpful replies (all 4 greetings, check-in replies, `"Good night! Rest well."`, `"Understood. I'll keep the answer brief."`, `"Tell me which part is unclear, and I'll explain it more simply."`, `"No. Never share passwords..."`, `"Yes. Send the problem and I'll check it steps."`).
- Several rubric-passing responses still contain garbled word blending (for example, medical advice starting with `"Sure, a doctor..."`, `"Water freezes at / 12..."`, and `"What makes a number prime?"` blending refusal phrases).
- General `everyday_qa` accuracy remains weak (`2/8` rubric, `0/8` clean) because the 1.07M-parameter base model only pretrained for 1,500 steps on literary English (`perplexity 156.24`), and 306 authored dialogue examples are too small for open-ended conversation.

**Therefore, `sft-v6-last` is a strong algorithmic milestone for from-scratch two-digit arithmetic, NOT a reliable general-purpose assistant, and must not replace a production chat service.**

## Reproduce

The `loelm-classics-candidate.yml` GitHub Actions workflow fetches the pinned source snapshot, trains the digit-split BPE tokenizer, builds the `worked_first` + `expanded` dataset, runs the multi-stage training curriculum, evaluates the full held-out book and all `3,427` arithmetic facts + `40` chat prompts, and uploads a 30-day workflow artifact containing the checkpoints and reports. Checkpoints and data are intentionally not committed to Git (`.gitignore`).

For a professional assistant, the next quality gates are:
1. A much larger, diverse, legally reviewed **modern** English corpus (beyond 19th-century literary prose) so general grammar stops blending words.
2. A substantially larger licensed instruction/dialogue corpus (tens of thousands of varied turns, not 306 examples).
3. Larger model capacity and GPU compute, plus division-specific curriculum/scratchpad improvements (the remaining `+`/`-`/`*` bottleneck is nearly closed; `/` is `30.49%`).
4. Repeatable human-reviewed conversational, factual, and safety evaluations before promoting any checkpoint.
