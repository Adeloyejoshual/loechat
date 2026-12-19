# Instruction-data source review: Databricks Dolly 15K

**Status: promising research lead, not approved for the candidate manifest. No dataset records were acquired or used for training.**

## Why investigate it

A bounded collection of human-written instruction/response examples could complement a broad-English pretraining mix and help LoeChat learn to answer clearly. Databricks describes Dolly 15K as approximately 15,000 employee-generated records across brainstorming, classification, closed/open QA, generation, information extraction, and summarization.

## Evidence inspected

- Repository: <https://github.com/databrickslabs/dolly>
- Inspected revision: `e2d664ddf06e0723d818dc56d6c522ead4bd881d` (repository `master` at review time). Pin the actual dataset release independently before acquisition.
- The repository root's SPDX metadata is Apache-2.0 for the code. Do not confuse that with the data terms.
- The root README separately describes the 15K corpus as released under CC-BY-SA and says it uses passages from Wikipedia in some closed-QA and summarization examples. The README does **not** specify a version in the inspected statement.
- `data/README.md` says the JSONL was moved to the separately hosted `databricks/databricks-dolly-15k` dataset. The records themselves were not available in the inspected GitHub tree, so no individual row, context passage, author attribution, revision, or licence field was checked.
- The README itself flags possible typos/factual errors and demographic limitations. The records are mostly instruction/response examples, not necessarily natural multi-turn dialogue or greetings.

## Decision and required next checks

Do not add Dolly rows to the candidate manifest yet. Before considering even a small subset:

1. Retrieve and pin the canonical dataset card, exact release/revision, data file, and complete licence text. Resolve which CC BY-SA version applies and required attribution/share-alike obligations for each redistributed artifact.
2. Inspect individual rows and referenced context. Where Wikipedia passages or third-party text appear, verify their source, revision, attribution, and applicable licence separately; the dataset-level label alone does not settle underlying third-party content.
3. Confirm records are English, retain stable record IDs and all source/attribution metadata, review privacy/safety/quality, and obtain human rights approval for the intended training and checkpoint distribution uses.
4. Keep this instruction source a capped supplemental slice of a broader English collection. It cannot supply modern prose pretraining, natural dialogue, or greeting coverage by itself.

If the exact record-level provenance or intended-use rights cannot be established, exclude the affected row. Do not infer permission from the GitHub code licence, ease of download, or an unspecified dataset-level CC BY-SA label.

## Current LoeChat state

This review advances source triage but does not make a training set. The candidate manifest remains absent; no data was downloaded, no rights were self-approved, no training started, and v2 remains untouched.
