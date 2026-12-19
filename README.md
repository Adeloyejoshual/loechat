# LoeChat — build LoeLM from scratch

The goal is to train and run LoeLM's own weights. LoeChat must not depend on a hosted LLM API or pretrained third-party model weights for generation. The local HTTP boundary between the chat backend and LoeLM inference process is only internal service plumbing; generation runs on LoeLM weights.

## Honest current state

LoeLM is a research prototype, not yet a reliable assistant. A byte-token model (roughly 373k parameters, 5,000 steps) and a separate 2,048-token BPE experiment (roughly 545k parameters, 3,000 steps) have been trained from scratch on a small corpus of historical literary works. A first-party arithmetic/chat fine-tuning pilot was also tested on exhaustive two-digit arithmetic facts, but it scored only 0.82% exact answers on 3,427 held-out problems and still failed held-out greetings. None of these checkpoints can reliably answer or reason. See [`loelm/EXPERIMENT_REPORT.md`](loelm/EXPERIMENT_REPORT.md) for held-out results and data provenance. More steps on these same books are not a path to professional capability.

## Path toward a capable self-owned model

1. **Build a broad, reviewed corpus.** Gather modern, diverse English prose and permitted instruction/dialogue examples. Record per-source rights, attribution, provenance, and exclusion rules; deduplicate and keep independent validation and test sets. Do not use private conversations or infer permission from public availability.
2. **Upgrade tokenization.** Train and evaluate a subword tokenizer on the approved corpus; byte tokens waste context and compute. Version the tokenizer with every checkpoint.
3. **Scale in measured stages.** Start with a small GPU-capable configuration and increase parameters, context, tokens, and compute only when held-out results improve. Preserve the best checkpoint, data hash, tokenizer version, config, and training log for each run.
4. **Train the base model, then instruction-tune it.** Next-token prediction on novels is not instruction following. Use a separately licensed, high-quality dialogue set and test the tuned model independently.
5. **Gate releases on behavior.** Evaluate factual QA, multi-step tasks, refusals, prompt robustness, and human-reviewed conversations—not perplexity alone. Do not serve a checkpoint that produces incoherent replies.
6. **Deploy only local weights.** Package the selected LoeLM checkpoint and inference runtime on owned or controlled hardware. No third-party model API is required or used for generation.

The current environment and data are enough for experiments, not for a professional-grade model. That requires substantially more lawful and varied training data, suitable GPU compute, and multiple evaluation/tuning cycles. The project should report that limitation rather than label a small checkpoint professional.
