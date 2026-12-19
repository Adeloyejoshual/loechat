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
- At the same pinned revision, the portal Terms of Service say (section 2.1) portal text and generated text are used for scientific purposes, including AI optimization. Section 2.2 says generated text does not give the submitting user exclusive usage or author rights. These statements are **not an explicit dataset redistribution/training licence for the published export**, do not resolve rights in user-submitted text, and do not establish record-level permission for our intended use.
- The repository privacy policy describes processing of personal data and data-subject rights. The data schema includes user identifiers and moderation labels; the reviewed supervised fine-tuning loader filters ready-for-export, review-approved English trees and drops deleted/synthetic messages, but that is not a documented PII-removal guarantee. A safe subset would need privacy/PII screening and a clear provenance process too.

## Decision and prerequisites

Do not ingest or train on OpenAssistant yet. The current evidence is insufficient: the repository software is Apache-2.0, but that is not the data licence; the portal terms describe service use but do not establish a clear public grant for the released records. Before any record can enter the candidate manifest, independently retrieve the canonical dataset terms and pinned release, confirm the grant permits the intended model-training use, retain required attribution, inspect row-level provenance/quality fields, filter English message trees without losing relevant turn context, inspect privacy/safety concerns, and have a human reviewer approve the use. A repository API license field, downloadability, terms about scientific use, or a loader's filters are insufficient.

If terms cannot be confirmed and documented, reject this lead and choose a source with clearer record-level permissions. Keep greetings as a distinct slice in any balanced conversation mixture; do not let it stand in for broader conversation/instruction coverage. Continue to keep the frozen evaluation prompts entirely out of training.

## Current LoeChat implication

The observed greeting and programming responses are not fixed by decoding tweaks: the model needs better, suitable training data. This source review does **not** meet that data gate, so it authorizes no training run and does not alter the untouched v2 checkpoint.
