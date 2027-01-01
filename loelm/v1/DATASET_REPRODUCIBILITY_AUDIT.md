# LoeLM V1 — Dataset Acquisition & Reproducibility Audit

Audit of the implementation at base commit
`de1413ae7626de7d217841ef59f3c6ffd97d9101` (PRs #44–#46 merged), performed
before any changes for this milestone. Baseline test evidence: with
`torch`, `tokenizers`, and `pyarrow` installed in a clean venv,
`python -m unittest discover -s loelm -p "test_*.py"` ran **207 tests, OK**.

## Controls already sound (kept unchanged)

- Packed FineWeb page provenance in `prepare_dataset_v1._packed_provenance_error`:
  both `rights_review_status` and `page_rights_review_status` must be
  `approved`, evidence must be JSON binding `document_id` + `content_sha256`,
  the 40-hex `source_revision`, `remote_archive_sha256`, and `parquet_row` are
  required, and the page URL must differ from the archive URL.
- Manifest snapshot hashing (`_manifest_snapshot`): the builder reports mixed
  "changed after snapshot" attacks correctly and pins manifest bytes in the
  schema-3 report; `prepared_inputs.verified_splits` bound train/validation
  bytes to that pinned report.
- Per-document content hashes are verified against payload bytes (whole file
  or exact `.utf8pack` byte range) before any text is used.
- Global normalized-text deduplication, deterministic document-level splits
  (`assign_split` on the source `document_id`), and builder-internal
  cross-split leakage checks on both text hashes and source-document IDs.
- Excluded sources (`EXCLUDED_SOURCE_SUBSTRINGS`) and frozen-evaluation input
  rejection are enforced in both pretraining and SFT builders.
- Acquisition (`acquire_fineweb_edu_shard`) verifies the pinned remote
  SHA-256 before extraction, streams bounded batches, keeps rows
  `pending_local_extraction`, and publishes generations atomically.

## Precise gaps found

| ID | Severity | Gap | Disposition in this milestone |
| --- | --- | --- | --- |
| G1 | **High** | No permission register existed. Packed evidence was a self-asserted JSON cell (`review:<register>/<entry>`) whose register entry lived outside the repo with no schema; nothing checked that a named entry existed or covered the exact page. Non-packed rows needed only the manifest's own `rights_review_status=approved` string. Anyone editing the manifest could self-approve. | **Fixed.** New `permission_register.py` schema + mandatory builder check (below). |
| G2 | **High** | The non-packed path required no licence basis, evidence location, reviewer, or review date at all; `dataset_license` was not even a required column. | **Fixed.** Same register check applies to packed and non-packed rows: register entry keyed by `(document_id, content_sha256)` must be human-`approved` and match dataset name, source URL, source revision (when present), and file name (non-packed); packed rows must cite the entry's `review_ref`. |
| G3 | Medium | Template revisions were unpinned for most catalog rows (`main`, short `fdf72ae`, `20231101.simple`), and the FineWeb catalog row had an empty `file_name`. Nothing forced an acquisition-time pin. | **Partially fixed.** The committed pinned dataset is content-addressed (exact payload SHA-256 per document). `REPRODUCIBILITY.md` requires a full revision pin at acquisition for external sources. The catalog template remains a pending catalog by design; actually acquiring/pinning external sources is a human step outside this milestone (no downloads performed). |
| G4 | Medium | Manifest bytes were not canonical: row order affected outcomes (first duplicate paragraph wins, which decides its split), and quoting/newlines were writer-dependent, so "the same manifest" was not a well-defined byte string across rebuilds. | **Fixed.** `reproducible_build.canonicalize` / `pin` emit sorted rows (by `document_id`, then `content_sha256`), fixed field order, `\n` terminators, `QUOTE_MINIMAL`. |
| G5 | Medium | No independent verifier or rebuild comparison existed. Leakage was checked only inside the builder (which then refused to write), and `dataset_report.json` embeds caller-supplied absolute paths, so report bytes are not portable across machines/directories. | **Fixed.** `reproducible_build.verify` re-checks report schema/policy, split bytes/hashes/counts, document-ID sets and their digests, document-level disjointness, and normalized-paragraph disjointness. `compare` verifies two rebuilds and compares manifest/register bytes, seed, split hashes, counts, and exact document-ID sets in a portable report (no absolute paths). **Residual:** `dataset_report.json` still records the paths it was invoked with (provenance); comparison deliberately ignores them. |
| G6 | Medium | Duplicate `document_id` rows were silently merged into one split unit (or fell back to `dataset:file`), so one ID could name two different source documents. | **Fixed.** Builder rejects repeats with `duplicate_document_id`; the register loader rejects one ID registered for two different content hashes. |
| G7 | Low | The builder accepted empty train/validation splits (failure deferred to tokenizer/training). | **Mitigated.** Verification requires non-empty train and validation splits for a `match` verdict. Builder behavior for partial fixtures is unchanged. |
| G8 | Low | Protected checkpoint SHA-256 values existed only in prose documents; no constant or automated check. | **Fixed.** `PROTECTED_CHECKPOINT_SHA256` in `config.py`, a preservation test, and `compare --check-protected-checkpoints`. Both files verified unchanged after this work. |
| G9 | Medium | The SFT builder (`prepare_sft_dataset_v1.py`) still trusts a row-level `rights_review_status` string with no register binding. | **Residual — out of scope.** This milestone prohibits SFT; no SFT dataset may be called permission-verified until the register check is extended to conversations in a later milestone. |

## Changes made for this milestone

- `loelm/v1/permission_register.py` (new): register schema
  (`review_ref, dataset_name, source_url, source_revision, file_name,
  document_id, content_sha256, licence_basis, evidence_location,
  human_verification_status, reviewed_by, reviewed_on`), strict loader
  (identifiable reviewer + date for approvals, evidence location required,
  unresolved-language rejection, one exact version per document ID, unique
  `review_ref`). The loader never derives approval from a licence label.
- `loelm/v1/prepare_dataset_v1.py`: `--permission-register` is now required;
  `--expected-permission-register-sha256` optionally pins register bytes.
  Per-row order: identity → exclusion → manifest approval flag → language →
  SHA format → packed provenance → payload hash → duplicate-ID → **register
  approval/binding** → split. Report schema raised to 4
  (`permission_register_sha256` recorded; per-split sorted `document_ids`
  and `document_ids_sha256` added).
- `loelm/v1/prepared_inputs.py`: `REPORT_SCHEMA = 4`,
  `POLICY = "permission-register-approved-english-v1"`; schema-3 and older
  reports are rejected downstream ("re-run dataset preparation"), matching
  the previous schema-bump precedent.
- `loelm/v1/reproducible_build.py` (new): `pin`, `canonicalize`, `verify`,
  and `compare` subcommands (see `REPRODUCIBILITY.md`).
- `loelm/v1/pinned_dataset/` (new): 20 first-party payload documents,
  `permission_register.csv`, canonical `source_manifest.csv` +
  `source_manifest.pin.json`, `PERMISSION_BASIS.md`, and
  `rebuild_report.json` from two clean-directory rebuilds (verdict `match`).
- `loelm/v1/config.py`: `PROTECTED_CHECKPOINT_SHA256` constants.
- Colab notebook cell 4 now requires the register path and its independent
  pin, like the manifest.
- Existing V1 tests were updated to write fixture registers through the real
  gate (no test exemptions), and `test_reproducibility.py` adds 24 tests for
  permission enforcement, packed register binding, pinning, rebuild
  matching, corruption/tamper detection, and split leakage.

## Restrictions compliance

No FineWeb (or any external) download, no Colab execution, no tokenizer
fitting, no pretraining or SFT, no checkpoint modification, and no automatic
permission approval were performed. The pinned dataset's register entries are
human records whose approval takes effect on review of this change (see
`pinned_dataset/PERMISSION_BASIS.md`). Nothing was merged.
