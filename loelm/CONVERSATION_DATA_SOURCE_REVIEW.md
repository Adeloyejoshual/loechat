# Conversation-data source review: OpenAssistant

**Status: research lead only; not approved for training. No records were downloaded or added to the corpus manifest.**

## Why investigate it

OpenAssistant describes a human-contributed instruction/dialogue dataset and publishes a loader that traverses multi-turn message trees. This is a closer fit to LoeChat's greeting and ordinary-help weakness than more literary pretraining.

## What the inspected repository supports

- Repository: <https://github.com/LAION-AI/Open-Assistant>
- Inspected revision: `f1e6ed9526f5817531f3ab85441a40b3671ddccb`
- The repository root has an Apache-2.0 license for the software repository. That license is **not by itself evidence of the rights to separately published conversation records**.
- `oasst-data/README.md` describes JSONL message/thread/tree records, BCP-47 language tags, and links to the training loader.
- `model/model_training/custom_datasets/oasst_dataset.py` filters for ready-for-export trees, an approved prompt review flag, the requested language, and removes deleted or synthetic messages from selected threads. These are useful screening ideas, not proof that every assistant reply is good or that every record is rights-cleared.
- The repository README points to a separately hosted final OASST2 dataset. The inspected GitHub documentation did not establish the exact data licence, dataset revision, attribution terms, or rights scope for individual records.

## Decision and prerequisites

Do not ingest or train on OpenAssistant yet. Before any record can enter the candidate manifest, independently retrieve the canonical dataset terms and pinned release, confirm the grant permits the intended model-training use, retain required attribution, inspect row-level provenance/quality fields, filter English message trees without losing relevant turn context, inspect privacy/safety concerns, and have a human reviewer approve the use. A repository API license field, downloadability, or a loader's filters are insufficient.

If terms cannot be confirmed and documented, reject this lead and choose a source with clearer record-level permissions. Keep greetings as a distinct slice in any balanced conversation mixture; do not let it stand in for broader conversation/instruction coverage. Continue to keep the frozen evaluation prompts entirely out of training.

## Current LoeChat implication

The observed greeting and programming responses are not fixed by decoding tweaks: the model needs better, suitable training data. This source review does **not** meet that data gate, so it authorizes no training run and does not alter the untouched v2 checkpoint.
