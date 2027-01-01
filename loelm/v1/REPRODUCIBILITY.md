# LoeLM V1 — Clean-Environment Rebuild Procedure

Goal: prove that the small pinned English dataset in
[`pinned_dataset/`](pinned_dataset/) rebuilds byte-for-byte from a clean
checkout — same manifest bytes, same permission-register bytes, same
document IDs per split, and same train/validation (and test) split hashes —
without trusting any pre-existing output directory.

Dataset preparation only. This procedure does **not** fit a tokenizer, train,
fine-tune, or touch checkpoints (beyond hashing the two protected ones).

## 1. Fresh environment

```bash
git clone https://github.com/Adeloyejoshual/loechat.git rebuild-work
cd rebuild-work
git checkout <PINNED_FULL_COMMIT_SHA>   # record this SHA in your run record
python3.11 -m venv .venv
.venv/bin/pip install -r loelm/requirements.txt   # pyarrow only needed for FineWeb acquisition, not this rebuild
```

Record the commit SHA independently (outside the rebuild directories) —
it is the `source_revision` basis for trusting the code you are about to run.

## 2. Verify the pins before building

```bash
cd loelm/v1/pinned_dataset
sha256sum source_manifest.csv       # must equal manifest_sha256 in source_manifest.pin.json
sha256sum permission_register.csv   # must equal permission_register_sha256 in source_manifest.pin.json
```

Current pins (also in `source_manifest.pin.json`):

- manifest: `d9976c559575e743cca6275924c1484e5af642881f03105a27c5b51a3b481b0b`
- register: `1d8d3f11ee99ebae2ddc73a2172d32dd7096aeca50169f13edb37078b4368990`

If either differs, stop: the checkout is not the pinned dataset. Do not
regenerate pins from the suspect copy.

## 3. Build twice, in two clean directories

Use one fresh output directory per build. Run from the repo root of each
clean copy (two separate checkouts, or one checkout reset between builds):

```bash
python loelm/v1/prepare_dataset_v1.py \
  --manifest loelm/v1/pinned_dataset/source_manifest.csv \
  --expected-manifest-sha256 d9976c559575e743cca6275924c1484e5af642881f03105a27c5b51a3b481b0b \
  --permission-register loelm/v1/pinned_dataset/permission_register.csv \
  --expected-permission-register-sha256 1d8d3f11ee99ebae2ddc73a2172d32dd7096aeca50169f13edb37078b4368990 \
  --payload-dir loelm/v1/pinned_dataset/payloads \
  --output-dir <FRESH_OUTPUT_DIR_A>
# repeat identically into <FRESH_OUTPUT_DIR_B>, from the second clean copy
```

Record each printed `Preparation report SHA-256` in your run record.
Note: the report embeds the paths it was invoked with, so report *bytes*
may differ if you pass different absolute paths; the comparison below
ignores paths and compares the pinned fields.

## 4. Compare the rebuilds

```bash
python loelm/v1/reproducible_build.py compare \
  --rebuild-a <FRESH_OUTPUT_DIR_A> --rebuild-b <FRESH_OUTPUT_DIR_B> \
  --output rebuild_report.json --check-protected-checkpoints
```

Expected: exit code `0`, `Rebuild verdict: match`. The report confirms, for
both builds:

- identical `manifest_sha256` and `permission_register_sha256`,
- identical split `sha256`/`bytes` for train, validation, and test
  (non-empty train and validation required),
- identical exact `document_ids` per split and their `document_ids_sha256`,
- document-level and content-level split disjointness re-verified
  independently of the builder,
- protected checkpoint SHA-256 values unchanged:
  `loelm-en-v2.pt` = `ea85e22d…b9197b2d`,
  `loelm-en-first.pt` = `ba039bc6…e0dff` (full values in the report).

A committed example generated from two isolated copies is
[`pinned_dataset/rebuild_report.json`](pinned_dataset/rebuild_report.json);
regenerate it after any code or dataset change (its `code_sha256` fields
pin the exact builder modules used).

Optional negative check: flip one byte in a *copy* of a split file and
re-run `compare` — it must exit `1` with verdict `mismatch`. Restore or
discard the corrupted copy afterwards.

Single-directory verification (no second build) is available as
`reproducible_build.py verify --prepared-dir <DIR>`.

## 5. External sources (e.g. FineWeb-Edu pages) — same rules, human step first

1. Acquire with the existing pinned script into private storage
   (`acquire_fineweb_edu_shard.py`); rows stay `pending_local_extraction`.
2. A human reviewer checks each page (language, underlying rights) and
   records one register entry per approved page:
   `review_ref` (matching the manifest evidence JSON), source identity
   (dataset, page URL, 40-hex source revision), exact `document_id` +
   `content_sha256`, licence/permission basis, and evidence location.
   A licence label alone never approves a page.
3. Canonicalize the reviewed manifest copy and record its SHA-256
   independently:
   `python loelm/v1/reproducible_build.py canonicalize --input <REVIEWED.csv> --output <PINNED.csv>`
4. Build twice and compare exactly as in steps 3–4, passing both expected
   pins. Never pin bytes obtained from the same untrusted copy you are
   about to train on.

## Notes

- SFT preparation follows the same pin rule: the pin flags are optional in
  code (fixtures may run unpinned), but for real preparation always pass an
  independently recorded `--expected-permission-register-sha256`, recorded
  outside Drive at review time — never hashed from the copy being loaded.
  An unpinned run does not verify register integrity. A passing gate proves
  the mechanics only; it does not establish that source permissions are
  legally sufficient or that a dataset is suitable for training.
- Splits are assigned by `sha256("loelm-v1:" + document_id)` buckets
  (85% train / 10% validation / 5% test by hash), so document IDs — not
  row order — decide splits; canonical row order additionally fixes
  duplicate-paragraph precedence.
- Dataset bytes do not depend on PyTorch/tokenizer versions; the report
  records the Python version and builder-module hashes for provenance.
- Re-running `pin` on unchanged register + payloads must reproduce
  `source_manifest.csv` byte-for-byte; if it does not, something changed —
  investigate, do not silently re-pin.
