# LoeLM v2: isolated experimental training path

This path records the user's explicit authorization for **experimental English-language training and testing only** on one pinned educational document. It does not establish legal rights, a licence, authorship ownership, or attribution obligations.

## Pinned input and authorization record

- Document: `Basic English Extension`
- Source revision: `3ce71eadd56dc08f15743efdce06142d396dafcc`
- Size: `7,292` bytes
- SHA-256: `02e5bfe2c28a08a5805436258bdca4eb51c21f132b031fc601a17a196c65d377`
- Authorization metadata: `loelm/experimental_training_authorization.json`
- Pending source-review record: `loelm/source_review_queues/basic_english_extension_review.csv`
- Rights/licence status: unresolved; do not represent as legally cleared
- Production approval: not granted
- Deployment authorization: not granted

The authorization validator verifies the local corpus bytes against the pinned SHA-256 and requires the experimental-only scope. It also fails if rights status is changed from unresolved, if legal permitted use is claimed, or if production/deployment approval is set to true. This is a record of project authorization, not a legal review.

## Run an experiment only after placing exact pinned bytes locally

The current branch's local `loelm/corpora/basic_english_extension.txt` is a different draft and does **not** match this pin. Do not use it for this experiment. Place the exact pinned GitHub document at:

```text
loelm/data/experimental/basic_english_extension.txt
```

Then validate the explicit experimental authorization and exact input hash:

```bash
python -m loelm.validate_experimental_authorization \
  --authorization loelm/experimental_training_authorization.json \
  --data loelm/data/experimental/basic_english_extension.txt
```

An isolated training run, when separately requested, uses:

```bash
python -m loelm.train_experimental \
  --data loelm/data/experimental/basic_english_extension.txt \
  --device cpu --steps 20 --sequence-length 32 \
  --embedding-dimension 32 --attention-heads 4 --layers 1 --batch-size 2
```

Outputs are restricted to `loelm/experimental_runs/`, which is Git-ignored. Existing-checkpoint warm starts, extra validation corpora, and external tokenizers are disabled in this path, so only the fixed pinned text is used; the built-in byte tokenizer is used by default. Every output is tagged `experimental_only`; the LoeLM inference service rejects that metadata. The standard training and fine-tuning paths reject experimental data/run directories and experimental-only checkpoints. The standard `loelm.train` and `loelm.finetune` entry points continue to require the existing rights-cleared candidate manifest and have not been relaxed.

This small document is for a bounded experiment, not a claim of model quality. Keep the frozen evaluation sets out of training and tokenizer fitting. Do not use an experimental checkpoint as `LOELM_CHECKPOINT_PATH`, deploy it, or promote it to the production candidate manifest. No training was performed as part of adding this path.
