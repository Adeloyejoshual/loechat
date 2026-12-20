# LoeLM simple-where-v1 (experimental candidate)

**Status: private research candidate only. Not production-approved or deployment-authorized.** This checkpoint is a narrow demonstration that the model can learn one short answer; it is not a general chat model. It was trained from LoeLM's own `loelm-en-v2.pt` weights and uses no external AI service or third-party model weights.

## Ask it this exact question

> What does the word where ask about?

Expected and observed deterministic response:

> The word where asks about a place.

The exact prompt and answer were present in the training set. This proves recall of that example, not generalization. A held-out paraphrase, “If I say where, what information am I asking for?”, produced `Whe asks about a place.` The semantic point was right, but the misspelling means that paraphrase is not a clean success.

## Training recipe

- Base checkpoint: `loelm/checkpoints/loelm-en-v2.pt`, SHA-256 `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`.
- Base model: 124,864 parameters; byte tokenizer; 128-token context.
- Training/validation: `train.jsonl` (20 curated prompt variants) and `validation.jsonl` (5 variants), derived from the permissioned first-party “Where asks about a place” fact. No customer or private conversation data.
- Rights manifest: `loelm/training_artifacts/recovery-v3/source_manifest.csv`, SHA-256 `d586d55c6a6c60c735c0b93f6572c0d23070fc53daa2f6816b4744966326837d`.
- 700 CPU fine-tuning steps; batch 8; sequence length 128; learning rate `1e-4`; dropout 0; seed `20261220`.
- Best validation loss: `1.2791` at cumulative step `5300` (from `2.8143`). Validation loss is not proof of broad chat quality.
- Candidate SHA-256: `4cf219052854c8dc9f990e4ee6355116c1f0d20bde16e12ae5101dff0ac09a0d`.

To reproduce from the repository root, run:

```sh
.venv/bin/python -m loelm.finetune \
  --base-checkpoint loelm/checkpoints/loelm-en-v2.pt \
  --train-data loelm/research_candidates/simple-where-v1/train.jsonl \
  --validation-data loelm/research_candidates/simple-where-v1/validation.jsonl \
  --data-manifest loelm/training_artifacts/recovery-v3/source_manifest.csv \
  --output loelm/experimental_runs/reproduced-simple-where-v1/loelm-where-v1.pt \
  --steps 700 --batch-size 8 --sequence-length 128 \
  --learning-rate 0.0001 --weight-decay 0.01 --dropout 0 \
  --warmup-steps 60 --cosine-lr --eval-interval 100 --eval-batches 4 \
  --seed 20261220 --experimental-only
```

## Serving / safety

The checkpoint metadata has `experimental_only=true`, `production_approval=false`, and `deployment_authorized=false`. It must only load with the existing explicit experimental-staging hash gate. The private preview uses the existing `/api/staging` path, which returns raw model output and labels the source as `model-generated`; it does not replace output with the production failure apology. Keep the baseline and Render deployment unchanged. Do not enter private data in staging.
