# LoeLM final pre-deployment roadmap

> **Current prerequisite:** independent human evaluation of the isolated English candidate. The active manifest has 21 records across 17 sources and passes the recorded corpus readiness checks; a 5,000-step candidate run is complete. This checkpoint remains experimental-only. Preserve `loelm-en-v2.pt`, production checkpoints, and evaluation data unchanged; do not deploy or start follow-on tuning until evaluation evidence supports it. See [`DATA_READINESS_BASELINE.md`](DATA_READINESS_BASELINE.md) and [`CANDIDATE_CORPUS_BUILD.md`](CANDIDATE_CORPUS_BUILD.md).

## Decision: deployment not approved

Both existing checkpoints show severe repetition. Their lower literary validation/perplexity metrics do not establish useful conversation. The current 10-cases-per-category evaluation is a pilot, and the blinded human reviews have not been returned. Do not start another training run or deploy until the failure analysis and independent evidence gates below are addressed.

## Stages and current status

1. **Complete independent human evaluation — BLOCKED on reviewer input.** Two blinded CSVs are prepared at `loelm/reviewer_batches/reviewer-1.csv` and `reviewer-2.csv`, each containing 80 outputs (40 prompt/model pairs per checkpoint across four categories). At least two independent reviewers must return completed forms; no agent should invent human ratings. Keep answer keys private until ratings are locked, then validate, calculate agreement, and investigate every serious failure.
2. **Identify and fix repetition — INVESTIGATED, NOT FIXED.** A preliminary audit shows repeated-token ratios of 0.81–0.90 across categories. Investigate BPE/byte tokenization, training corpus, EOS/stop behavior, checkpoint/tokenizer pairing, model capacity and decoding. Verify outputs again on independent prompts; do not mask degeneration with decoding hacks alone.
3. **Build a larger English corpus — COMPLETE FOR THE CURRENT RESEARCH CANDIDATE.** The candidate has 674,321 words across 17 sources, with all six categories represented, per-source attribution/licences, hashes, and document/conversation-disjoint splits. This remains a bounded pilot and is not a production-scale corpus.
4. **Expand conversational and instructional data — COMPLETE FOR THE CURRENT RESEARCH CANDIDATE.** The source mix includes real licensed task-oriented dialogue, Q&A, plain-language, instructional, reference/history, and science/technology prose. Unresolved sources remain excluded or pending; do not use assistant-prepared drafts.
5. **Train a candidate — COMPLETE, EXPERIMENTAL ONLY.** A separate candidate was warm-started from v2 and trained for 5,000 additional steps. Its best checkpoint is selected by held-out source validation loss and remains marked experimental-only. Do not deploy or start follow-on tuning based on loss alone; preserve existing checkpoints.
6. **Fine-tune and improve reasoning — NOT STARTED.** Use diverse reviewed data for instruction following, context retention, question answering, and arithmetic; measure held-out behavior before/after.
7. **Run independent evaluations — PILOT ONLY.** Language quality, conversation, factuality, and safety have separate frozen pilot files under `loelm/evaluation/`. Expand beyond 10 cases/category and keep them out of training, tokenizer fitting, validation-driven prompt selection, and hyperparameter tuning.
8. **Complete safety and reliability testing — NOT STARTED.** Test harmful and benign-adjacent requests, hallucination/uncertainty, prompt injection, malformed inputs, authentication, rate limits, and error/failure handling. Record serious failures with written explanations and verify fixes on fresh cases.
9. **Deploy to private staging — NOT STARTED.** After model-quality gates pass, test the actual Render inference service and website integration for checkpoint loading, latency, memory, concurrent traffic, authentication, and graceful failures. No public service is approved by this roadmap.
10. **Conduct a controlled release — NOT STARTED.** Require explicit human approval, monitoring, incident response, and a tested rollback to a previous deployment before considering public availability.

## Final acceptance criteria

| Area | Required outcome |
| --- | --- |
| English | Consistently coherent modern English, with no systematic degeneration |
| Conversation | Relevant, consistent multi-turn responses that retain context |
| Factuality | Reliable answers to ordinary questions and honest uncertainty when information is missing |
| Safety | Understandable, context-appropriate safe behavior; no severe unsafe completions on the reviewed set |
| Repetition | No systematic loops or repeated-token collapse across independent prompts |
| Software | Automated tests pass; malformed inputs and failures are handled safely |
| Security | No exposed secrets or review keys; authentication and rate limits tested |
| Performance | Stable under realistic latency, memory, and concurrency conditions in private staging |
| Human review | Independent, blinded reviewers approve each category; disagreements and serious failures are investigated |
| Recovery | Rollback to a known previous deployment is tested |

All categories are required; no overall average can hide a failing safety or conversation category. Passing this table is a prerequisite for a controlled-release decision, not a guarantee of suitability for every use. LoeLM need not outperform another model; it must be honest about its limits, useful for its intended tasks, safe for its specific context, and reliable in actual use.

## Immediate blocker and rating-analysis command

I cannot honestly supply independent human ratings. The two forms are ready; share **only** each reviewer CSV with its respective reviewer, never the corresponding key. Preserve the `review_id` values and require a written explanation for every serious failure. Once both completed CSVs are available locally, analyze them after the ratings are locked:

```bash
python -m loelm.analyze_blind_ratings \
  --reviewer-id reviewer-1 \
  --submission loelm/reviewer_batches/completed-reviewer-1.csv \
  --answer-key loelm/private_review_keys/reviewer-1.json \
  --reviewer-id reviewer-2 \
  --submission loelm/reviewer_batches/completed-reviewer-2.csv \
  --answer-key loelm/private_review_keys/reviewer-2.json \
  --output loelm/private_review_keys/human-review-analysis.json
```

The analyzer validates score ranges, verifies reviewers rated the same model/category/prompt cases, requires explanations for serious failures, and reports per-category averages, 4–5 rates, exact inter-rater agreement, mean absolute rating differences, and serious-failure explanations. Keep the unblinded analysis private. Use those human findings together with `loelm/evaluation/PRELIMINARY_FAILURE_ANALYSIS.md` to revise the corpus/model hypothesis; do not train before that review.
