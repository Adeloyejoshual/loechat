# Pinned dataset — permission basis

This document is the evidence record referenced by every entry in
[`permission_register.csv`](permission_register.csv) for the small pinned
first-party dataset in this directory.

## What is covered

- The 20 payload documents under `payloads/`, each bound in the register by
  its exact `document_id` (`loelm-v1-pinned:<slug>`) and `content_sha256`.
- No other files, edits, or future versions are covered. Changing one byte
  of a payload changes its hash, the register entry no longer matches, and
  dataset preparation rejects the document until a human reviewer records a
  new entry.

## Basis

The payloads are first-party texts written for this repository as part of the
LoeLM V1 dataset-acquisition and reproducibility milestone. The authors grant
permission to use these exact texts for LoeLM model training and to
redistribute them in this repository, with attribution to the LoeLM
contributors. This is a specific first-party permission for this project; it
is not a claim that the texts are public domain or released under CC0/CC-BY.

## Human verification

Each register entry records `human_verification_status=approved`, the named
reviewer (`Adeloye Joshua Damilare`, repository owner), and the review date.
Approval is a human decision recorded in the register and confirmed by
reviewing the change that introduces it; no code derives approval from a
licence label, file name, or any other metadata. These entries were merged
with the dataset in PR #47 and re-verified against the pinned bytes in the
acquisition/permission-verification milestone (see
[`REVIEW_RECORD.md`](REVIEW_RECORD.md)); preparation still fails closed
if the register file, its pin, or any payload hash does not match exactly.

## Scope limits

- Attribution to the LoeLM contributors must be retained in source metadata
  and training records.
- This basis does not cover `loelm/evaluation/` data (frozen, review-only),
  excluded sources listed in `loelm/v1/config.py`, or any external dataset.
- External sources (for example FineWeb-Edu pages) require their own
  per-document register entries with per-page evidence before use; the
  dataset-level licence label is never sufficient.
