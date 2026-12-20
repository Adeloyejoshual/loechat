# Experimental training run: Basic English Extension

**Date:** 2026-12-19
**Project:** LoeLM v2
**Scope:** Experimental English-language training only
**Status:** Completed; not production-approved and not deployment-authorized

## Source and authorization

- Document: `Basic English Extension`
- GitHub revision: `3ce71eadd56dc08f15743efdce06142d396dafcc`
- Input size: 7,292 bytes
- Input SHA-256: `02e5bfe2c28a08a5805436258bdca4eb51c21f132b031fc601a17a196c65d377`
- Authorization record: `loelm/experimental_training_authorization.json`
- Rights/licence/attribution: unresolved; this run does not establish legal clearance.
- Production approval: not granted. Deployment: not authorized.
- The separate 30,003-word local draft was not used.

## Run configuration

- Initialization: random weights; no checkpoint warm-start
- Device: CPU
- Steps: 20; batch size: 2
- Sequence length: 32
- Embedding dimension: 32; attention heads: 4; layers: 1
- Parameters: 22,080
- Learning rate: 0.0003; dropout: 0.1; seed: 42
- Training/validation token counts: 6,564 / 730 (chronological 90/10 split of this one short document)
- Evaluation interval: 5 steps; 2 batches per estimate

## Observed losses

| Point | Training loss | Validation loss |
| --- | ---: | ---: |
| Initial | 5.5519 | 5.5634 |
| Step 5 | 5.4941 | 5.5013 |
| Step 10 | 5.3953 | 5.4108 |
| Step 15 | 5.3380 | 5.3115 |
| Step 20 / best | 5.2616 | 5.2627 |

The loss decreased during this tiny run. That is only a next-token training signal on a small, narrow source; it does **not** demonstrate coherent, factual, safe, or useful chat behavior. No independent benchmark or human response evaluation was run in this turn.

## Output and safeguards

- Output path: ignored `loelm/experimental_runs/basic-english-extension-candidate.pt`
- Checkpoint metadata verified: `experimental_only=true`, rights unresolved, production approval false, deployment authorization false, no initial checkpoint
- Inference guard check: rejected this checkpoint as expected
- Existing v2 checkpoint was not used or modified
- Output checkpoint is local/ignored and is not included in Git changes
