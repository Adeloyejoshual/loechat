# simple-where-v2 fine-tuning report

**Status: isolated experimental candidate; not approved or authorized for production.** This run fine-tuned LoeLM v2 for one narrow question-answering fact. It does not establish general chat ability, and its checkpoint must not replace the served model.

## Run record

- Base checkpoint: `loelm/checkpoints/loelm-en-v2.pt`
- Base SHA-256: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- Candidate artifact (local, ignored by Git): `loelm/experimental_runs/narrow-qa-v2/loelm-where-v2.pt`
- Candidate SHA-256: `c321ee290bac43a6735653351cc62294c0ee8190fc2cce21413f5ef02ac25e6f`
- Dataset: `loelm/research_candidates/simple-where-v1/{train,validation}.jsonl`
- Training rows: 20; validation rows: 5
- Training file SHA-256: `399b32e12368342b4f0685819586be4225682858a16f2646ec0910ca91f6ba40`
- Validation file SHA-256: `19a693ea5d733ace287478b311ab616a6a27ce89b0c57785eadbcbf47220f057`
- Source manifest: `loelm/training_artifacts/recovery-v3/source_manifest.csv`
- Source manifest SHA-256: `d586d55c6a6c60c735c0b93f6572c0d23070fc53daa2f6816b4744966326837d`
- Fine-tuning: 700 steps; batch size 8; sequence length 128; learning rate `1e-4`; weight decay `0.01`; dropout 0; cosine schedule with 60 warmup steps; seed `20261221`; CPU.
- Best validation loss: `1.2679` at cumulative step 5300, down from `2.8143` at the start of this run.
- Checkpoint metadata: `experimental_only=true`, `production_approval=false`, `deployment_authorized=false`.

## Generation spot check

Greedy decoding, up to 45 new tokens:

| Prompt | Output | Note |
|---|---|---|
| `What does the word where ask about?` | `The word where asks about a place.` | Exact training prompt; recall only. |
| `If I say where, what information am I asking for?` | `Whe asks about a place.` | Held-out paraphrase; semantic keyword check passes, spelling is wrong. |

The keyword smoke check reports 2/2 because both outputs contain “place”; this is not a correctness or quality score. The misspelling remains a failure on the paraphrase.

## Decision

Do **not** promote or serve this candidate as a general assistant. It remains isolated. The run shows this small dataset can teach recall of one fact, but the misspelling on the held-out paraphrase shows it has not learned robust generalization. The existing serving checkpoint was not modified.

The binary is intentionally excluded from Git. Reproduction requires the base checkpoint and dataset files identified above; hashes are recorded here to detect mismatches.
