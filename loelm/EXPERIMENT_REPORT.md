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

See `loelm/evaluation/PRELIMINARY_FAILURE_ANALYSIS.md` for a provisional, explicitly non-human output audit of the two tracked byte-token checkpoints across the four separate review categories.

## Reproduce

The `loelm-classics-candidate.yml` GitHub Actions workflow fetches the pinned source snapshot, trains the digit-split BPE tokenizer, builds the `worked_first` + `expanded` dataset, runs the multi-stage training curriculum, evaluates the full held-out book and all `3,427` arithmetic facts + `40` chat prompts, and uploads a 30-day workflow artifact containing the checkpoints and reports. Checkpoints and data are intentionally not committed to Git (`.gitignore`).

For a professional assistant, the next quality gates are:
1. A much larger, diverse, legally reviewed **modern** English corpus (beyond 19th-century literary prose) so general grammar stops blending words.
2. A substantially larger licensed instruction/dialogue corpus (tens of thousands of varied turns, not 306 examples).
3. Larger model capacity and GPU compute, plus division-specific curriculum/scratchpad improvements (the remaining `+`/`-`/`*` bottleneck is nearly closed; `/` is `30.49%`).
4. Repeatable human-reviewed conversational, factual, and safety evaluations before promoting any checkpoint.

## Modern English, Context 256, Dialogue-v1, Division-v1 & 4-Benchmark Evaluation

Following the prioritized plan (~70% modern English pretraining & data quality, ~20% dialogue & QA, ~10% division curriculum), all four tracks were built from scratch with verified, commercially reusable licenses (`CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`) pinned to exact GitHub commit SHAs — see [`loelm/MODERN_DATA_SOURCES.md`](MODERN_DATA_SOURCES.md) (explicitly rejecting non-commercial `openstax/*`, `progit/progit2`, `LIMA`, and `stanford_alpaca`).

### Data pipeline & provenance (local, gitignored under `loelm/data/`)

- **Modern English pretraining (`loelm/prepare_modern_corpus.py`):** 16 pinned modern prose repos (`the-turing-way`, `gsa-plainlanguage`, `18f-*`, `carpentries-instructor`, `swcarpentry/*`, `datacarpentry/*`, `librarycarpentry-overview`, `google-styleguide`) + `google-taskmaster` (TM-1/2/4, 30,915 deduplicated dialogs) + a small slice of `classics/training.txt` (*Anne of Green Gables* `classics/test.txt` strictly untouched). Whole-document / `conversation_id` SHA-256 splits; 624 duplicate paragraphs removed globally.
  - `pretrain_train.txt`: **5,574,323 chars / 1,766,515 tokens** (**65.6%** modern prose, **23.5%** Taskmaster everyday dialogue, **10.8%** classics slice).
  - `pretrain_val.txt`: **632,697 chars / 200,906 tokens**; `pretrain_test.txt`: **541,060 chars / 172,087 tokens**; `modern_prose_test.txt`: **204,840 chars / 60,171 tokens**.
  - `tokenizer-modern-digits.json` (`vocab=2048 --split-digits`, SHA-256 `417d70a98218347d2c56c3a45bb95fba95287210dbb19e1dfbb33406d49a4343`): **0.294 tokens/char** on modern prose (vs. 0.407 on classics).
- **Dialogue & QA (`loelm/prepare_dialogue_data.py` -> `dialogue-v1`):** `6,034` train turns (`146` new unique first-party assistant examples × 10 = `1,460`, `306` v3 non-arithmetic × 3 = `918`, `3,656` Taskmaster from the disjoint train `conversation_id` split), `555` unseen val, `693` unseen test, **0 synthetic arithmetic**. Separate frozen **`knowledge_eval.jsonl`** (`50` unseen prompts across 7 categories).
- **Division curriculum (`loelm/create_division_curriculum.py` -> `division-v1`):** `1,369` train / `182` val / `261` test mathematically verified, key-disjoint problems across 6 stages (`exact_small`, `exact_large`, `remainder`, `decimal`, `word_problem`, `verify_quotient`), each with explicit `Step 1..4 / Answer: / Check:`. `encode_instruction()` updated to preserve multi-turn `User:/Assistant:` prompts without double-prefixing; `train.py` gained optional `--validation-data` for strict whole-document validation.

### CPU capacity & memory benchmark (`4L / 4H / 128d`, `vocab=2048`, 2 vCPUs / 3.8 GiB RAM)

| Context | Batch | Params | ms/step | tok/s | Peak RSS |
|---|---:|---:|---:|---:|---:|
| `128` | 8 | 1,071,872 | 171.5 ms | 5,970 | 844.7 MB |
| `128` | 16 | 1,071,872 | 312.2 ms | 6,559 | 977.7 MB |
| **`256`** | **8** | **1,088,256** | **392.2 ms** | **5,221** | **1,054.0 MB** (live training ~1,371 MB) |
| `256` | 16 | 1,088,256 | 815.9 ms | 5,020 | 1,364.0 MB |

`ctx=256, bs=8` was selected: faster per token and 310 MB lighter than `bs=16`, and fits full multi-step `division-v1` examples (e.g., 170 tokens) that would have been truncated at `ctx=128`.

### Modern candidate runs (all local checkpoints, gitignored)

- **`loelm-en-modern-base.pt`** (SHA-256 `790b4a3e3eef77c2ca51d3e3228d98708d69e1d4708d30dc7db87116d45da6cb`): 1,500 steps (`bs=8, ctx=256, lr=1e-3, warmup=100, cosine, wd=0.05`, 637.4s). Val loss dropped monotonically `7.6333 -> 4.2044`. Held-out test: `modern_prose_test` **loss `4.7403` / ppl `114.47`**, `pretrain_test` **loss `4.0768` / ppl `58.96`**, `classics/test.txt` **loss `5.6757` / ppl `291.69`**. Greedy prose continuations still enter bullet loops (`- Consider the data.`) because raw markdown checklists remain common and 1,500 steps is undertrained.
- **`loelm-en-modern-sft-last.pt`** (SHA-256 `501df5d11c728bdf33f911a881893d9d2b4a946d865f9dc2234bb5b1c455c3df`): +1,600 SFT steps on `modern_sft_v1` (`conversation_fraction=0.70, lr=6e-4`, 344.7s). Val `arith 4.4080 -> 1.4674`, `conv 5.7547 -> 3.8986`.
- **`loelm-en-modern-div-last.pt`** (SHA-256 `c9beb77da4e5c013e00359ce988516c1844e1b2c93e30c610f6694447d2317f7`): +1,200 SFT steps on `modern_sft_div` (`conversation_fraction=0.45, lr=4e-4`, 331.5s). Val `arith 1.6793 -> 0.6144`, `conv 3.8951 -> 3.9129`.
- **`loelm-en-modern-chat.pt`** (SHA-256 `f4e14e29cabc1eb065ae7c7c9aff8a4a9c423131a8a6f44f3bae99d4224ac94f`): +1,000 best (+1,200 run, 209.6s) pure-conversation SFT from `modern-base` on `modern_dialogue_clean` (`75%` original/v3 assistant + `25%` Taskmaster, **0% arithmetic**). Best val `conv 3.6416`.

### Four-benchmark comparison (`loelm/evaluate_benchmarks.py`)

> Perplexity on Benchmark 1 & Taskmaster is only strictly comparable within the same tokenizer; `sft-v6-last` uses the classics BPE tokenizer, while `modern-*` use `tokenizer-modern-digits.json`. All four models are scored verbatim on identical test prompts and facts.

| Checkpoint | Total Steps | B1 Modern Prose ppl | B1 Classics ppl | B2 TM Asst ppl | B2 Frozen v3 Chat | B3 Knowledge QA (50) | B3 No-Arith-Leak | B3 No-Loop | B4 v3 Arith (200) | B4 Division Ans / Both (180) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sft-v6-last` (existing milestone) | 14,500 | 20,951.78 | 37,669.27 | 8,175.14 | **21/40** | 4/50 | 74% | **100%** | **164/200** | 0 / 0 |
| `modern-sft-last` | 3,100 | 619.83 | 629.07 | **37.23** | 15/40 | 4/50 | 98% | 78% | 4/200 | 0 / 0 |
| `modern-div-last` | 4,300 | 916.31 | 820.99 | 38.43 | 14/40 | **7/50** | 64% | 86% | 1/200 | **14** / 0 |
| `modern-chat` (no arith) | 2,500 | **578.35** | **585.65** | 54.66 | 14/40 | 4/50 | **100%** | 74% | 0/200 | 0 / 0 |

### Honest findings & deployment decision

**Do NOT deploy or replace `loelm-en-v2.pt` (or `sft-v6-last.pt`) yet.** Raw human review exposed four clear engineering lessons:
1. **Taskmaster ratio ("order-bot" collapse):** At ~60% Taskmaster in `modern-sft-last` / `modern-div-last`, booking phrasing (`"What would you like to order?"`) hijacked greetings and farewells. Capping Taskmaster to `<= 25%` improved `val conv` by `0.26` (`3.8986 -> 3.6416`).
2. **`"Step 1:"` cross-task trigger collision:** Adding `division-v1` in Stage 2 drove `B3` `no_arith_leak` down from `98%` to `64%` — teaching prompts like `"How do I take better notes?"` triggered `"Step 1: Find a number that multiplied by 1..."`. Division/math curricula need an explicit task/domain cue or separate capacity budget rather than colliding with `"Step 1:"` prose teaching.
3. **Training-step & capacity ceiling:** `sft-v6-last` achieved `77.97%` full arithmetic after `14,500` cumulative steps but catastrophically forgot English prose (`ppl 20,952`) and leaked arithmetic on `26%` of unseen `B3` prompts. Conversely, the modern `ctx=256` runs preserved `36×` lower English perplexity (`578` vs `20,952`) and `0%` arithmetic leakage (`modern-chat`) with only `2,500–4,300` steps, but remained severely undertrained for multi-task arithmetic + knowledge + open-ended chat in 1.09M parameters (and suffered repetition loops under greedy decoding).
4. **Reproducible next step:** Run `.github/workflows/loelm-modern-candidate.yml` (and scale on GPU) with a much larger modern prose corpus (optionally adding audited HF `databricks/databricks-dolly-15k` CC BY-SA 3.0 and `OpenAssistant/oasst1` Apache-2.0), strip markdown bullet checklists, expand unique first-party QA far past 452 examples, decouple `"Step 1:"` math triggers from prose teaching, and scale capacity (`256d/6L/8H`) before re-evaluating all four benchmarks with human review.

---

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
