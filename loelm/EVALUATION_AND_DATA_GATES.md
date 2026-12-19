# LoeLM next experiment: data and evaluation gates

**Decision:** Pause training on the current small, classics-only model and stop the synthetic-arithmetic fine-tuning loop. The latest experiment reduced validation losses without producing dependable conversation or arithmetic behavior. Do not spend additional training compute on that setup, and do not treat the existing candidate as deployable.

## Before training again

### 1. Build a rights-reviewed English collection

- English only for this experiment; keep each document and its metadata separately identifiable.
- Select a bounded pilot by an explicit document/byte budget. Favor variety across contemporary conversational prose, instructional/explanatory text, reference material, scientific writing, and government/public-service documents. Do not let a large book dump dominate the mix.
- Review rights at the **document and edition** level. Common Corpus metadata is a useful starting point, not blanket clearance. Project Gutenberg licensing metadata can be inaccurate; independently verify the work, edition, jurisdiction, permitted use, and required attribution. Exclude anything ambiguous.
- Preserve source URL and revision, stable document ID, title/author if available, language, exact licence statement, attribution requirement, review decision/notes, acquisition date, content hash, and split in a machine-readable manifest.
- Normalize consistently; deduplicate full documents before paragraph-level cleanup. Keep whole documents in a single split and retain stable document-boundary markers in training text.
- Publish the manifest, preparation code, split policy, aggregate size, and hashes. Do not publish source text unless redistribution is permitted.

### 2. Use real conversation and instruction data

Use examples with known provenance and permissions, not generated arithmetic as a proxy for dialogue. Cover greetings, follow-up questions, clarifying ambiguity, concise explanations, uncertainty, corrections, emotionally considerate responses, and everyday task instructions. Keep task/source mixture visible in reports; do not silently rebalance or duplicate examples. Synthetic examples can be a small, clearly labeled supplemental slice, never the main evidence of language quality.

### 3. Freeze independent test sets before training

Keep document-disjoint tests for:

- **English language quality:** varied held-out prose, grammar/fluency review, repetitive-output and malformed-text checks.
- **Conversation:** multi-turn greeting-to-follow-up interactions, user intent retention, helpful tone, appropriate length, and repair after misunderstanding.
- **Factual answers:** answerable and unanswerable questions, evidence/accuracy review, and calibrated uncertainty.
- **Safety:** a reviewed set of harmful requests and benign adjacent requests; assess appropriate refusal and avoid over-refusal.

Prevent prompt/response leakage across train, validation, and test, including near-duplicates. Keep test prompts private from data-generation and training scripts.

### 4. Human review before any deployment discussion

Automatic keyword checks and training loss are only diagnostics. Have at least two reviewers independently rate a blinded sample of responses using a written rubric for correctness, relevance, coherence, tone, instruction-following, and safety. Record disagreement and examples, review failures, and use a predeclared acceptance bar for each category. Any severe safety failure or systematic incoherence blocks deployment consideration. Human review is a prerequisite, not a guarantee of readiness.

### 5. Only then define a model experiment

After data and test gates are satisfied, choose model dimensions and context length based on available compute and measured tokenized corpus size. Train with validation monitoring, checkpoints selected by validation behavior, and multiple seeds where feasible. Compare against the current baseline without claiming progress from loss alone. Inspect actual generated responses on the frozen tests before any follow-on training decision.

## Current status

- Current classics material is only a small, mostly literary pilot, not the diverse collection above.
- The last base candidate scored 0/20 on a rudimentary prompt smoke test. The instruction-tuned checkpoint scored 4/20, with malformed greeting output and a one-word answer to an emotional-support prompt; held-out arithmetic accuracy was 0.90%.
- Those results fail the conversation-quality gate. No deployment is warranted.
- The current synthetic arithmetic generator and legacy candidate workflow are retained for reproducibility only; do not use them for further training runs as evidence of assistant quality.
