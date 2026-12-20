# Simple-chat SFT pilot

**Decision: failed gate; do not deploy.** This was an isolated private research experiment intended to test whether the existing first-party simple Q&A/dialogue examples could improve short chat replies. The baseline service/checkpoint was not modified.

## Setup

- Base checkpoint: `loelm/checkpoints/loelm-en-v2.pt` (SHA-256 `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`); 124,864 parameters, byte tokenizer.
- Training data: approved first-party seed-derived `sft_train.jsonl` (46 examples; SHA-256 `79d85daf3359c813f4346befd7546fdc7ac163b35a109a7e3b05b927ba75a854`).
- Validation: 7 held-out source examples (`sft_validation.jsonl`, SHA-256 `199a09d5582c7f8555315dedd32bdcb35346778fa426e2e9dc10fd9428c33953`). The source manifest hash is `d586d55c6a6c60c735c0b93f6572c0d23070fc53daa2f6816b4744966326837d`.
- Training: 500 CPU SFT steps, batch 8, max sequence 128, learning rate 1e-4, conversation sampling fraction 0.6; output marked experimental-only and isolated under `loelm/experimental_runs/simple-chat-v1/`.
- Candidate checkpoint SHA-256: `7f3c56d951e75f271d2a84d287357d413d23f4c3720965f1025766c76c72f8c6` (ignored local artifact; not committed).

## Results

- Validation combined loss improved from `2.8599` to best `2.5109` at cumulative step 5,100.
- On the frozen 20-prompt `loelm/real_prompt_benchmark.jsonl` (SHA-256 `09fb7c7770aee21fc2a6564d1219eb2b61b5e5df98bda8998b9582a00ec51ccb`), greedy decoding with 40-token cap:
  - Baseline: **0/20** automatic checks passed.
  - Candidate: **0/20** automatic checks passed.
- Candidate outputs remained malformed (e.g. fragments such as “You is ane…”). Loss improvement did not transfer to held-out response quality.

## Outcome

The candidate does **not** meet the simple-chat quality gate. It was not served, promoted, or deployed, and the live baseline remains untouched. This pilot shows that the 46-row SFT set and current byte-level checkpoint are insufficient. A larger, rights-approved, varied assistant dataset and a chat-aligned model/tokenization pipeline are required before another candidate is worth training. The keyword benchmark is only a smoke test; any later candidate also needs human review.
