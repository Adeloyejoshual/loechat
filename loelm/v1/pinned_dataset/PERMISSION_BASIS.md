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

## Basis — the grant record itself

This file **is** the inspectable grant record for the 20 payloads: it is
version-controlled, was merged with the dataset in PR #47, and every
register entry's `evidence_location` points here. Anyone can inspect it —
and the exact works it covers — in the repository history. It is a written
first-party grant by the texts' authors (repository contributors), recorded
and named here, not a licence label inferred by code.

- **Grantor:** the authors of the payload texts (LoeLM contributors;
  reviewed and recorded by Adeloye Joshua Damilare, repository owner).
- **Works covered:** exactly the 20 payloads listed in
  `permission_register.csv` / `source_manifest.csv` by `document_id` and
  `content_sha256` — no other files, edits, or future versions.
- **Review/recorded date:** 2027-01-01 (the `reviewed_on` date on every
  register entry).

## Scope of permission granted

For the exact texts above, the authors grant permission to:

- **copy** them (including making the copies needed to build, test, and
  back up datasets);
- **store** and archive them, in this repository and in private dataset
  storage used for this project;
- **modify** them for dataset preparation — including splitting into
  paragraphs/documents, cleaning, reformatting, encoding, and mixing with
  other permitted texts in a prepared dataset;
- **prepare datasets** from them (manifests, registers, splits, pins);
- **use them for the intended future training** of LoeLM models
  (pretraining, and fine-tuning if a separate pinned SFT record is later
  created — this grant is for these texts, whatever prepared form they
  are trained on);
- **redistribute** the exact texts in this repository, with attribution to
  the LoeLM contributors retained in source metadata and records.

No other rights are granted or implied (for example, no trademark rights).
This is a specific first-party permission for this project; it is not a
claim that the texts are public domain or released under CC0/CC-BY, and it
does not license anyone else's text.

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
