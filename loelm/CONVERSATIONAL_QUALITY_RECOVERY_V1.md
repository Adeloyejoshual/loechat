# LoeLM Conversational Quality Recovery v1

**Decision: candidate remains experimental; do not deploy.** A new isolated checkpoint was trained and compared with the checkpoint identified by the live response screenshot. The candidate learns the licensed dialogue training distribution and fixes EOS behavior under greedy decoding, but it still fails the independent conversational smoke tests and frequently produces malformed or repetitive text. The current production model remains unchanged.

## Executive result

- The screenshot checkpoint hash, `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`, exactly matches local `loelm/checkpoints/loelm-en-v2.pt`.
- Its architecture is 124,864 parameters, byte tokenizer, 259 vocabulary IDs, and a 128-token context. The checkpoint has 5,000 training steps but no bundled tokenizer config or recorded `best_validation_loss`; inference therefore uses the legacy byte tokenizer. The checkpoint’s vocabulary and IDs match that tokenizer.
- The observed repetitive output is a model/training failure, not a Tavily-generated answer. For an identical `User: Hey\nAssistant:` prefix, the baseline assigned probability **0.809** to a space as the next byte (entropy **0.889 nats**). Its production-style generations reached the cap without EOS on **20/20** benchmark prompts and all 20 had at least one mechanical warning.
- An isolated 1,500-step Taskmaster SFT candidate improved held-out Taskmaster assistant loss from **2.899 to 1.972** (perplexity **18.15 to 7.18**) on a conversation-ID-disjoint test split. This is a substantial *in-domain likelihood* gain, not proof of helpful answers.
- Under the same live sampling settings, the candidate still had **0/20** exact/keyword smoke-test passes and **17/20** mechanically flagged outputs. A representative greeting became “Whe whan willlll ik the you…” rather than the baseline’s “and the the…”. It is not ready for users.
- With greedy top-1 decoding, the candidate emitted EOS on 20/20 short benchmark prompts; at the live `temperature=0.2, top_k=10` settings it emitted EOS on **0/20**. The repeat collapse therefore persists under the actual sampling configuration.
- The inference pipeline now reserves context for the entire completion so generation cannot silently roll early prompt tokens out of the model’s 128-token window. The input byte budget remains **127**; it was not increased.

## Exact checkpoint, tokenizer, and model path

The runtime screenshot identifies the same SHA-256 as the local v2 checkpoint. Its stored metadata is:

| Property | v2 production checkpoint |
|---|---:|
| SHA-256 | `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d` |
| Training steps / tokens | 5,000 / 2,272,358 |
| Recorded validation tokens | 252,485 |
| Vocabulary | 259 IDs: UTF-8 bytes 0–255, PAD 256, BOS 257, EOS 258 |
| Model | 64 dimensions, 4 attention heads, 2 Transformer layers |
| Context | 128 tokens |
| Checkpoint tokenizer metadata | absent; inference falls back to the same byte tokenizer |
| Inference sampling defaults | temperature 0.2, top-k 10, max 120 requested tokens |

`loelm/inference.py` loads the explicit checkpoint, restores its bundled tokenizer or the legacy byte default, and rejects a vocabulary-size mismatch. For this exact checkpoint there is no BPE/byte mismatch: checkpoint vocabulary 259, PAD 256, and the tokenizer’s 0–255/BOS/EOS mapping are aligned. The candidate was warm-started from v2 and retains that exact vocabulary, tokenizer mapping, parameter count, and context size.

The screenshot’s model label is `unlabeled`, matching the service default when `LOELM_EXPERIMENT_LABEL` is not set. I cannot inspect the live Render process environment from this checkout because no live inference URL/credentials were supplied; the screenshot’s checkpoint hash is the runtime identity evidence used here.

## Root-cause findings

### 1. Model-level collapse is directly measurable

The v2 checkpoint’s next-byte distribution after the “Hey” assistant prefix is highly concentrated: space `0.809`, newline `0.088`, quote `0.050`; entropy is `0.889` nats. The older saved failure diagnostic independently records a next-byte distribution dominated by space/newline and a same-prompt greedy continuation with “the” at **22/24 words (91.7%)**. This is an unstable, low-diversity model distribution, not merely a UI label or a source-link display problem.

After dialogue SFT, the candidate’s first-byte distribution on that prefix is less concentrated (top bytes `W .146`, `O .143`, `H .136`, `T .086`; entropy `3.054` nats), but its complete outputs still repeat fragments such as “you … tou to to …”. A more varied first token alone is not a coherent-response result.

### 2. EOS is barely supervised by old plain-text pretraining

The baseline checkpoint’s training metadata records one long plain-text token stream. `load_token_data()` encodes that stream with one BOS at its start and one EOS at its end; random 128-token training windows therefore see essentially one EOS target across about 2.27 million tokens. The baseline produced no EOS on the 20-prompt production-style smoke evaluation. This accounts for the observed tendency to run until the 120-token cap.

SFT’s `encode_instruction()` instead adds and supervises an EOS after every assistant response, while masking prompt tokens. The candidate reaches EOS on all 20 prompts with greedy top-1, showing that repeated assistant-end supervision corrects the stopping signal in that decoding regime. But EOS still fails to appear under the service’s low-temperature top-k sampling on the 20-prompt test, and the words before it remain poor.

### 3. Training material and legacy training loss have limits

The original v2 training corpus and its source-level token-frequency report are not in the checkout. The checkpoint has no data hash, no training-loss history, and no best-validation-loss field, so the original exact corpus quality/token distribution and its training-vs-validation curve cannot be reconstructed. The saved v2 evaluation record reports loss **2.2799**, perplexity **9.7759** on **252,484** held-out tokens, but that next-byte metric did not predict conversational ability. Evaluating v2 on the newly rebuilt modern-prose validation text gives loss **2.5966**, perplexity **13.42**; this different corpus is useful as a reference only and is not directly comparable to its original validation result.

The model’s tiny capacity (124,864 parameters), byte-level tokenization, 128-token context, and weak conversational objective are also limiting. Byte tokens spend one token per UTF-8 byte, so long prompts and outputs consume the context rapidly. Lower validation loss on one text distribution cannot establish answer relevance, factuality, or fluency.

### 4. The reported “18 prompt tokens removed” does not match the displayed request diagnostics

For the exact v2 configuration, byte tokenization means a 19-byte prompt becomes 19 byte tokens plus BOS = **20** tokens. The live panel reports `19/127 bytes`, `20/20 tokens used`, and a 128-token context. With those numbers, this checked-in service code cannot have removed 18 tokens before generation. The panel’s separate “18 removed” line is internally inconsistent with its 20/20 fields and needs verification against one correlated live request/response and the deployed service revision.

There is a separate, reproducible context issue: `model.generate()` uses a sliding 128-token window on each step. With 20 prompt tokens and 120 generated tokens, the final generations can no longer attend to the first **12** prompt tokens. With a 110-token web-augmented prompt, a 120-token completion would evict most of that prompt. This was not accurately represented by the previous pre-generation-only truncation diagnostic.

`loelm/inference.py` now preserves BOS and the newest input suffix, then caps generation to `context_window - prompt_tokens`. For example, 20 prompt tokens in a 128-token model permit at most **108** generated tokens; 110 prompt tokens permit **18**. Requested and effective output limits are both reported. This preserves the context used to answer, but does not make an inadequate model coherent. The backend’s 127-byte prompt cap remains unchanged.

## Dataset and candidate training

The experiment used the existing pinned, rights-reviewed Google Taskmaster releases (Taskmaster-1, -2, and -4), whose source manifest records **CC BY 4.0** and required attribution. No hosted model/API or pretrained third-party weights were used. `prepare_modern_corpus.py` rebuilt the pinned modern corpora and conversation-ID splits; `prepare_dialogue_data.py` emitted source-tagged examples. The SFT filter selected only rows with `source=google-taskmaster` and `license=CC-BY-4.0`; it excluded project-written examples and all non-Taskmaster rows. Evaluation files were not used for training.

To preserve the v2 tokenizer/context budget, assistant targets were restricted to 8–100 UTF-8 bytes rather than silently clipped. This produced 6,441 training examples, 490 validation examples, and 621 held-out test examples across 14 task domains. The preparation report retains SHA-256s and per-domain counts in the ignored local artifact at `loelm/experimental_runs/quality-recovery-v1/data/source_manifest.json`.

Training configuration:

| Setting | Value |
|---|---:|
| Base | v2 checkpoint above; read-only warm start |
| Objective | assistant-only SFT with EOS target per response |
| Optimizer | AdamW; learning rate `1e-4`, weight decay `0.01` |
| Steps | 1,500 additional (global best step 6,500) |
| Batch / context | 8 / 128 byte tokens |
| Warmup / schedule | 100 warmup steps, cosine decay |
| Dropout / seed | 0.05 / 5107 |
| Training examples | 6,441 |
| Validation / test examples | 490 / 621; conversation-ID-disjoint |
| Best sampled validation assistant loss | `1.9540` (starting sampled loss `2.8462`) |
| Experimental checkpoint | `loelm/experimental_runs/quality-recovery-v1/loelm-quality-recovery-v1.pt` |
| Candidate SHA-256 | `40245662271002f6c960fc0da2b6bb975b7d45bab8a054ef8b93098991497b4c` |

The checkpoint is marked `experimental_only=true`, `production_approval=false`, and `deployment_authorized=false`; it remains under the ignored experimental-runs directory and is rejected by production inference guards. Existing v2 and first-generation checkpoints were not overwritten.

## Evaluation results

All generation comparisons used the same prompts, same checkpoint-compatible byte tokenizer, and CPU inference. Automatic text checks are mechanical only; no independent human ratings were available. `loelm/real_prompt_benchmark.jsonl` is a small smoke set, not a validated general capability benchmark.

### Held-out Taskmaster assistant-target likelihood

| Model | Training rows | Train loss / PPL | Validation rows | Validation loss / PPL | Held-out test rows | Test loss / PPL |
|---|---:|---:|---:|---:|---:|---:|
| v2 baseline | 6,441 | 2.9125 / 18.40 | 490 | 2.8812 / 17.83 | 621 | 2.8989 / 18.15 |
| SFT candidate | 6,441 | 2.0053 / 7.43 | 490 | 1.9624 / 7.12 | 621 | 1.9716 / 7.18 |

The held-out test loss improves **32.0%** (2.899 → 1.972) and perplexity improves **60.4%** (18.15 → 7.18) on the same Taskmaster assistant-response distribution. This is real in-domain progress; it does not generalize automatically to everyday open-domain questions.

### Independent real-prompt smoke tests, production sampling

Same fixed 20 prompts, `temperature=0.2`, `top_k=10`, max 120 requested, same per-prompt seeds. Prompt plus completion was constrained to the 128-token context. **Exact/keyword checks: 0/20 for both models.**

| Model | Mechanically flagged | Reached effective cap | EOS |
|---|---:|---:|---:|
| v2 baseline | 20/20 | 20/20 | 0/20 |
| SFT candidate | 17/20 | 20/20 | 0/20 |

The three fewer mechanical flags are not evidence of semantic correctness: the candidate still produced gibberish and repetitive word fragments. Under greedy top-1 on the same benchmark, candidate EOS was 20/20 versus baseline 0/20, but the candidate was still mechanically flagged 20/20. The difference between greedy and live sampling shows why a stopping fix alone is insufficient.

### Greetings, short questions, factuality, and multi-turn conversations

The frozen evaluation pilot files were run separately with production sampling, 120 tokens requested and context-preserving output caps. Counts below are **mechanical output flags**, not human quality pass rates:

| Frozen pilot | Prompts | v2 flagged | Candidate flagged | Candidate EOS |
|---|---:|---:|---:|---:|
| Greetings | 20 | 19 | 18 | 1 |
| Conversation / multi-turn | 30 | 28 | 26 | 0 |
| Factuality | 30 | 26 | 24 | 0 |
| Language quality / short responses | 30 | 25 | 21 | 0 |

Most candidate responses in every category remained unusable. A sampled greeting began “Whe whan willlll ik the you…”; a short factual response contained “Oke what you tou to you…”; multi-turn responses often ended after a fragment. These pilot sets do not include enough cases or human ratings to support a model-quality claim.

### Web-search context tested separately

A local prompt-builder test placed a fixed retrieved snippet into the existing 127-byte budget; no Tavily request was made. For “What is the capital of France?”, the plain prompt used 48 byte tokens including BOS; the web-context prompt used 110/128 tokens and left only 18 completion tokens under the new context-preserving cap. Neither baseline nor candidate correctly used the retrieved “Paris” context; the candidate emitted “Okere what you the”. Web search remains optional retrieval only, and LoeLM remains the sole final-response generator. This shows that a tiny prompt budget plus this checkpoint does not provide useful grounded answers.

## Deployment recommendation

**Do not deploy this checkpoint. Keep the current production checkpoint isolated from this candidate.** The candidate measurably learns Taskmaster response patterns and improves in-domain held-out loss, and response-end supervision is better under greedy decoding. However, it has not demonstrated coherent greetings, general factual answers, or multi-turn conversation with production sampling; it receives zero smoke-test passes and emits overwhelmingly flagged output. The source data is task-oriented, not broad open-domain dialogue, and only 1,500 SFT steps were run.

A follow-up should wait for a substantially broader, rights-approved conversational/QA mix (with source-family-held-out evaluation), better token-efficient model/context capacity, and repeated blinded human evaluation. Do not promote based on validation loss, EOS rate, or a few fewer mechanical flags. Any later candidate must be separately hashed and evaluated before explicit deployment approval.

## Files changed in this recovery

- `loelm/build_quality_recovery_sft.py` — reproducible, source/license-filtered, response-length-bounded dataset preparation.
- `loelm/test_build_quality_recovery_sft.py` — verifies source/license and response-budget filtering.
- `loelm/generation_budget.py` — prompt fitting and context-preserving generation budget helper.
- `loelm/inference.py` — preserve BOS/recent prompt tokens; bound output length to remaining context; report requested/effective limits.
- `loelm/quality_diagnostics.py` — report context-limited generation and prompt preservation.
- `loelm/test_generation_budget.py`, `loelm/test_quality_diagnostics.py` — regression coverage for context and diagnostics.
- `frontend/src/components/ChatDebugPanel.jsx` — display requested vs effective output cap.
- `backend/services/replies/builtinReplies.js`, `backend/services/replies/builtinReplies.test.js` — greetings now go to LoeLM instead of a fixed canned reply; search still skips greeting-only prompts.

The experimental checkpoint, downloaded source trees, prepared datasets, and evaluation outputs are local ignored artifacts under `loelm/experimental_runs/quality-recovery-v1/` and `loelm/data/`; they were intentionally not added to Git.
