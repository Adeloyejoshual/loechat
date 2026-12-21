# LoeChat — build LoeLM from scratch

The goal is to train and run LoeLM's own weights. LoeChat must not depend on a hosted LLM API or pretrained third-party model weights for generation. The local HTTP boundary between the chat backend and LoeLM inference process is only internal service plumbing; generation runs on LoeLM weights.

## Honest current state

LoeLM is a research prototype trained 100% from scratch (no hosted LLM API and no pretrained third-party weights). Upgrading from byte/merged-BPE `answer_first` training (0.82% exact arithmetic, 0/4 pilot chat) to a **1.07M-parameter digit-split BPE model with causal `worked_first` scratchpads, `dropout=0.0` curriculum SFT, operation weighting, and 306 first-party dialogue examples** pushed full held-out two-digit arithmetic accuracy (`3,427` unseen facts) to **77.97%** (`+`: **100.00%**, `-`: **99.60%**, `*`: **91.16%**, `/`: **30.49%**), with **40/40 (100%)** zero arithmetic leakage on held-out chat prompts and **21/40 (52.5%)** on a tightened automated conversation rubric (`2/4` on the original pilot prompts). However, manual review shows only ~12/40 held-out chat replies are clean and coherent (several rubric passes still blend words). See [`loelm/EXPERIMENT_REPORT.md`](loelm/EXPERIMENT_REPORT.md) for the full progression table, SHA-256 dataset hashes, and honest manual review. It is **not** yet a reliable general-purpose assistant.

## Path toward a capable self-owned model

1. **Build a broad, reviewed corpus.** Gather modern, diverse English prose and permitted instruction/dialogue examples. Record per-source rights, attribution, provenance, and exclusion rules; deduplicate and keep independent validation and test sets. Do not use private conversations or infer permission from public availability.
2. **Upgrade tokenization.** Train and evaluate a subword tokenizer on the approved corpus; byte tokens waste context and compute. Version the tokenizer with every checkpoint.
3. **Scale in measured stages.** Start with a small GPU-capable configuration and increase parameters, context, tokens, and compute only when held-out results improve. Preserve the best checkpoint, data hash, tokenizer version, config, and training log for each run.
4. **Train the base model, then instruction-tune it.** Next-token prediction on novels is not instruction following. Use a separately licensed, high-quality dialogue set and test the tuned model independently.
5. **Gate releases on behavior.** Evaluate factual QA, multi-step tasks, refusals, prompt robustness, and human-reviewed conversations—not perplexity alone. Do not serve a checkpoint that produces incoherent replies.
6. **Deploy only local weights.** Package the selected LoeLM checkpoint and inference runtime on owned or controlled hardware. No third-party model API is required or used for generation.

The current environment and data are enough for experiments, not for a professional-grade model. That requires substantially more lawful and varied training data, suitable GPU compute, and multiple evaluation/tuning cycles. The project should report that limitation rather than label a small checkpoint professional.

## Deploying LoeLM inference

The Node chat backend requires a separately running LoeLM inference service. See [`loelm/DEPLOYMENT.md`](loelm/DEPLOYMENT.md) for the Dockerfile, required matching service secrets, private-service setup, readiness checks, and a live generation smoke test. A deployment is not verified until that smoke test and an end-to-end chat request succeed on the actual hosting plan.

## Backend runtime configuration

- Set `DATABASE_URL` to the supported CockroachDB/PostgreSQL-compatible database. Database connections require TLS certificate validation; use `DATABASE_CA_CERT` when a private CA is required.
- Set `AI_MODEL_URL` and `AI_MODEL_API_KEY` for the internal LoeLM inference service. The chat backend does not download or hot-reload model weights; restart the inference process to load a changed checkpoint.
- Keep `LOECHAT_STAGING_MODE` off for normal service. If private staging is enabled, configure a random `LOECHAT_STAGING_ACCESS_KEY` of at least 32 characters. The staging UI prompts for this key and retains it only in the current browser tab's session storage.
- If deployed behind a reverse proxy, set `TRUST_PROXY_HOPS` to the exact trusted proxy count so IP-based request limits use the correct client address. The default is `0`; do not set this to an arbitrary value.
- A `.env` value cannot rename a Render service URL or map an Arena path. A custom hostname requires control of the domain and its DNS plus a custom-domain mapping at the hosting/provider layer. If `arena.ai` is fronting the app, configure its reverse proxy to route the requested path to Render; `CORS_ORIGINS` only controls browser origins and does not create that route.
