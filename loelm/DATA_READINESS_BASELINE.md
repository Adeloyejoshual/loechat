# LoeLM data-readiness baseline

**Current milestone: the first genuinely approved English training corpus.** LoeLM is at a data-readiness checkpoint, not a model-training checkpoint. Data quality, documented permissions, and reproducibility take priority over producing another checkpoint.

## Current status

| Item | Status |
| --- | --- |
| Next milestone | First genuinely approved English training corpus |
| Active candidate manifest (`data_sources_en_candidate.csv`) | Empty: zero eligible datasets |
| Dataset safeguards | Keep existing safeguards unchanged; do not weaken the validator to enable training |
| Lin Says sources | Pending; evidence and prepared-text verification remain unresolved |
| OpenStax sources | Pending; chapter-level licence, attribution, content, and third-party-rights reviews remain unresolved |
| Modern-corpus sources | Require document-level approval under the existing safeguards |
| Evaluation data | Excluded from training and kept separate |
| `loelm-en-v2.pt` and production checkpoints | Preserve unchanged |
| New experimental or production training | Not authorized under this baseline until the approved corpus passes existing safeguards |

A source being present in a source inventory, described as licensed in a report, or used in an earlier experiment does not by itself make it eligible for the active candidate manifest. Collection-level statements and workflow status are not substitutes for required document-level evidence and approval. The manifest validator is a fail-closed gate, not a legal determination.

## Required progression

1. Resolve source-level evidence and complete the required human review for each proposed document. Restore or reconstruct missing prepared text only where appropriate, then verify it against its pinned source and recorded hash.
2. Keep unresolved Lin Says, OpenStax, and modern-corpus records out of the active candidate manifest. Record explicit decisions and required licence, attribution, content-completeness, third-party-rights, and permitted-use evidence for every candidate document.
3. Populate `data_sources_en_candidate.csv` only with records that satisfy every existing safeguard. Do not use evaluation data or evaluation-derived material for training, tokenizer fitting, validation-driven prompt selection, or tuning.
4. Run the existing validator and resolve every failure. Training remains blocked unless the validator passes and the corpus is otherwise approved under the project’s review process.
5. Only after those gates pass may a separately authorized experimental candidate be considered. Preserve `loelm-en-v2.pt`, production checkpoints, and all evaluation data.

The current queue-by-queue findings and evidence needed to resume review are recorded in [`DATA_SOURCE_REVIEW_BLOCKERS.md`](DATA_SOURCE_REVIEW_BLOCKERS.md). The per-source evidence-recovery checklist is in [`DATA_EVIDENCE_RECOVERY_CHECKLIST.md`](DATA_EVIDENCE_RECOVERY_CHECKLIST.md).

This baseline records project status and safeguards; it does not establish legal rights, a licence, authorship, or permission to use any source.
