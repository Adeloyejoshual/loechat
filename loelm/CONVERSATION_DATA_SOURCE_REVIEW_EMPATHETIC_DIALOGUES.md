# Conversation-data lead: EmpatheticDialogues

**Status: promising open-domain conversation lead; not acquired, queued at record level, or approved for training.**

## Repository evidence inspected

- ParlAI task documentation: <https://github.com/facebookresearch/ParlAI/tree/a29567f7ce76992fd1f03c51ba9e3b155a37ea51/parlai/tasks/empathetic_dialogues>
- Inspected repository revision: `a29567f7ce76992fd1f03c51ba9e3b155a37ea51`.
- The task README describes 25,000 conversations grounded in emotional situations and explicitly states that the dataset is released under CC BY 4.0. The repository includes a `LICENSE_DOCUMENTATION` text containing the CC BY 4.0 terms. This is promising source documentation, not final rights clearance for individual records or contributors.
- The data is described as two-speaker, empathetic/open-domain conversation with situation and emotion metadata. Its scope may complement, but does not replace, general assistant/instruction and programming-help data.
- The dataset files were not fetched or inspected; no utterance text, record hashes, or local queue entries were created. The earlier EmpatheticDialogues implementation repository has no clear repository-level license metadata; this review relies on the dedicated ParlAI task documentation, pinned above.

## Human review required before acquisition

Before creating any record-level queue or downloading text, inspect the pinned task's provenance and original paper/methodology; verify the CC BY 4.0 grant and attribution details for the actual released records; check contributor consent/terms, privacy, sensitive emotional disclosures, safety, and any third-party material. Pin the exact release artifacts, hash them, define an appropriately small and balanced subset, and exclude evaluation data. Any prepared documents must pass the existing validator and human rights review. No blanket approval follows from the task README.

## Fit

Potentially the strongest current lead for ordinary multi-turn conversation and natural responses, but it is emotionally framed dialogue rather than assistant-user help. Consider only a capped supplement if the document-level review is satisfactory. No training was started; preserve `loelm-en-v2.pt` unchanged.
