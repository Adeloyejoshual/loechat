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

## First-party instruction-tuning pilot

To test the next stage without external APIs, a deterministic generator creates 3,200 elementary arithmetic prompts with short worked checks, 20 first-party conversational examples, 400 validation questions, and a separate 400-question arithmetic test set plus four held-out conversational prompts. The supervised fine-tuner masks prompt tokens so loss is applied only to assistant responses. It warm-started the 3,000-step BPE model and trained for 1,000 additional steps; assistant-target validation loss fell from 5.59 to 0.84.

That low validation loss did **not** translate to generalization. On 400 unseen arithmetic questions, exact-result accuracy was only **0.75%**; generated calculations often changed the operands. On all four held-out chat prompts, it replied with arithmetic fragments rather than greetings or useful answers. This checkpoint is a failed capability candidate and must not be used for chat. The experiment demonstrates why a lower training/validation loss alone is not evidence of correct reasoning. The synthetic generator is deliberately narrow and cannot replace a broad, independently authored instruction corpus or more capable architecture.

## Reproduce

The `loelm-classics-candidate.yml` GitHub Actions workflow fetches the pinned source snapshot, builds the train/test split, trains the candidate, evaluates the full separate test text, and uploads a 30-day workflow artifact containing the checkpoint and reports. The checkpoint is intentionally not committed to Git; local data and model outputs are ignored by `.gitignore`.

For a professional assistant, this is only a small baseline. The next quality gates are a much larger, diverse, legally reviewed modern-English corpus; instruction/dialogue data with an explicit licensing audit; repeatable held-out conversational and safety evaluations; and substantially more training compute. Do not promote a candidate based on literary perplexity alone.
