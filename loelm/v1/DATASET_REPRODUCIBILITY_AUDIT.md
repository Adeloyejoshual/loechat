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
| G9 | Medium | The SFT builder (`prepare_sft_dataset_v1.py`) still trusts a row-level `rights_review_status` string with no register binding. | **Fixed in follow-up PR #48 (merged).** `--permission-register` is now mandatory for SFT; each record needs a stable `document_id` with an exact approved entry binding the canonical record `content_sha256`, `source`, and input file name. Row flag alone is never sufficient; reports are schema 2 with the register SHA-256 recorded. Merged to `main` as merge commit `30339ac11d7d458fe0c34b970c41066fae583eb3`. See “Follow-up” below. |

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
`pinned_dataset/PERMISSION_BASIS.md`). Nothing was merged at that time; this
milestone was subsequently merged as PR #47, and the G9 follow-up below was
merged as PR #48.

## Follow-up: SFT permission-register enforcement (PR #48, merged)

Merged to `main` as merge commit
`30339ac11d7d458fe0c34b970c41066fae583eb3` (2027-01-01). G9 is closed by a
narrow change to `prepare_sft_dataset_v1.py` only (plus tests/docs/notebook):

- `--permission-register` (CLI) / `permission_register_path` (API) is
  mandatory; the register is loaded fail-closed before any output is created,
  and `--expected-permission-register-sha256` optionally pins its bytes.
- Every record must carry a stable `document_id`, unique within the input
  (duplicates rejected), and an exact approved register entry keyed by
  `(document_id, record_content_sha256)` — the SHA-256 of the exact parsed
  record's canonical JSON — additionally matching the record `source` and the
  input file name. Missing, pending, rejected, mismatched, and duplicate
  provenance are rejected with explicit reasons; the row-level
  `rights_review_status=approved` flag remains necessary but not sufficient.
- The input is read once as an opaque byte snapshot (no reopen window);
  evaluation/experimental input rejection now also covers the register path.
- Reports move to schema 2 (`rights_policy=permission-register-approved-sft-v1`,
  `permission_register_sha256` recorded); accepted rows carry `document_id`,
  `content_sha256`, and `permission_review_ref`. Conversation-level splits,
  evaluation-contamination rejection, and the leakage check are unchanged.
  Duplicate `conversation_id` values across different documents are now
  rejected explicitly (previously they silently shared a split).
- No checkpoints, tokenizer files, pretraining datasets, or model
  configuration were changed; no training or tokenizer fitting was performed.

**Remaining limitations.** The register digest pin is optional in the API/CLI
(as with pretraining), so without an independently recorded pin a substituted
register that still parses can approve different bytes. This optionality is a
code-level limitation, not a recommended operating mode: **for real dataset
preparation, an independently recorded register SHA-256 pin is required
procedure** — record the digest outside Drive and outside the register copy
itself when the register is reviewed, and pass it via
`--expected-permission-register-sha256`. Never derive the pin by hashing the
suspect register copy being loaded. (Unpinned runs remain possible for test
fixtures only; they do not verify register integrity.) The canonical record
hash covers the parsed JSON record, so register authors must hash the
finalised record exactly as the builder parses it (field order/whitespace in
the raw line do not matter; any field value change does). There is still no
committed pinned SFT dataset or two-build SFT comparison artifact.

A passing test suite establishes that the gate mechanics work; it does not
establish that the underlying source permissions are legally sufficient, or
that any dataset is suitable for training. No tokenizer fitting, pretraining,
or SFT has been started, and none should be started on the strength of the
gate alone — source permissions and dataset suitability remain human review
decisions.

## Follow-up: human-reviewed dataset acquisition milestone

Before any training milestone, the committed pinned dataset was put through
an explicit acquisition/permission-verification pass (see
`pinned_dataset/REVIEW_RECORD.md` for the full record):

- **Evidence reviewed per source**: all 20 first-party payloads' register
  entries were checked against `PERMISSION_BASIS.md` (reviewer Adeloye
  Joshua Damilare, 2027-01-01, approved, first-party grant with attribution)
  and their exact `content_sha256` bindings recomputed. The five external
  catalog rows (FineWeb-Edu, Simple English Wikipedia, Gutenberg, OASST,
  Dolly) remain `pending_local_extraction` — reviewed as proposals, not
  acquired, downloaded, or approved.
- **Independent pins**: manifest `d9976c55…` and register `1d8d3f11…`
  SHA-256 values recorded in `source_manifest.pin.json` and the review
  record; CI now re-hashes the committed bytes against them
  (`PinnedDatasetArtifactTests`).
- **Independent rebuild**: two clean builds from the pinned inputs compared
  `match`, identical to the committed `rebuild_report.json` (train 16 /
  validation 2 / test 2 documents).
- **Quality / English / separation screen**: 20 docs, 40 paragraphs,
  8,285 bytes, strict UTF-8/ASCII, 0 duplicate normalized paragraphs, 0
  overlap with the 420 evaluation strings; splits disjoint. This string-level
  result — and a max token-Jaccard of 0.22 — does **not** establish freedom
  from broader semantic or source contamination of the evaluation set;
  paraphrase- or source-level contamination would evade both checks and
  needs human/source-level review.
- **Grant traceability & scope**: `PERMISSION_BASIS.md` was strengthened into
  the explicit inspectable grant record (grantor, covered works by exact
  hash, date) granting copy, store, modify-for-preparation, dataset
  preparation, intended training use, and redistribution with attribution.
  Pins are cross-checked in CI across locations outside the verified files
  (pin record, review record, `REPRODUCIBILITY.md`), and tamper tests prove
  CI fails when a payload, manifest hash, permission entry, or rebuild
  report is deliberately changed.
- **Non-conclusion**: the dataset is a small controls fixture. Reproducible
  and permission-recorded for its exact first-party bytes is not
  training-ready, and CI passing is not evidence of legal sufficiency for
  any other source. No tokenizer fitting, pretraining, or SFT was started;
  protected checkpoints unchanged.

## Follow-up: independently evidenced acquisition (PR #51 verdict addressed)

PR #51 strengthened integrity/docs but, as recorded there, a self-authored
first-party grant record does not independently establish legal authority.
The next milestone therefore acquired a real external source with retained
upstream evidence instead of expanding the fixture:

- **Source**: Standard Ebooks *Pride and Prejudice* at pinned commit
  `91ffbebc833e7e4d06730afbb81a6024dc92e7cc` (archive SHA-256
  `4960ccb3…`); acquisition script verifies archive + `LICENSE.md` hashes
  fail-closed and writes register entries `pending` unless a human
  reviewer/date are supplied (`acquire_pride_and_prejudice.py`).
- **Evidence retained byte-for-byte**: upstream `LICENSE.md` (public-domain
  source text; edition contributions under CC0 1.0), colophon (provenance:
  Austen 1813 → Distributed Proofreaders/Project Gutenberg transcription →
  Standard Ebooks edition), production notes (editorial changes disclosed).
- **Human review**: `acquired_dataset/LICENCE_REVIEW.md` records the
  permitted-use analysis (life+70/life+100 terms expired for an author who
  died in 1817; CC0 edition layer; restrictions incl. no cover/colophon
  branding reuse) by the named reviewer, confirmed on merge.
- **Pin + rebuild**: 61 chapter documents pinned (manifest `bd3008e9…`,
  register `e452c0bd…`); two clean rebuilds `match` (train 54 /
  validation 6 / test 1 source documents after quality filtering).
- The 20-document fixture is unchanged and remains a controls fixture only.
  Permission-evidenced + reproducible still is not training-ready; no
  tokenizer fitting, pretraining, or SFT was started.

## Follow-up: corpus expansion + independent evaluation design

Still no training. Two additions, each with its own evidence/pins:

- **Expansion source**: Twain's *Huckleberry Finn* (pinned commit
  `bc5d473a…`, 43 chapters) acquired via the new generic
  `acquire_standard_ebooks.py` into `acquired_dataset/huckleberry-finn/`
  — different author, genre, register (American vernacular/dialect), and
  subject from Austen. Own retained `LICENSE.md`/colophon, own
  `LICENCE_REVIEW.md` (Twain d. 1910: life+70/100 expired), own pins
  (manifest `bebfa972…`, register `8847174e…`), two-build verdict `match`.
  Sources stay separately pinned; no combined corpus is built yet.
- **Independent evaluation**: Shelley's *Frankenstein* (1831 text, pinned
  commit `ada1de28…`) acquired **eval-only** into
  `independent_evaluation/` — 40 held-out texts + 53 continuations selected
  mechanically and disjointly, provenance recorded, full text not committed
  as payloads. CI enforces quarantine (no training manifest/register
  references the source; zero exact overlap with all training payloads).
  The design doc records the limits: source-disjoint + string screens do
  not prove semantic independence, and the frozen `loelm/evaluation/` suite
  is untouched and unreplaced.
- Pride and Prejudice remains an acquired, reproducible source — not proof
  of sufficient suitable training data. No tokenizer fitting, pretraining,
  SFT, or checkpoint changes.

## Follow-up: Milestone 54 corpus quality audit

Read-only audit (`audit_corpus_quality.py` → `CORPUS_QUALITY_AUDIT.md` /
`corpus_quality_audit.json`, reproduced byte-for-byte in CI) over the two
training sources. Headline measured results: 104 documents, 4,213 payload
paragraphs, 231,531 words, 10,486 vocabulary types (documented tokenization);
near-even word balance (52.5% Austen / 47.5% Twain) but only two
19th-century novels; builder quality filters reject 19.1% (Austen) and
38.0% (Twain) of payload paragraphs, mostly short dialogue; 33 exact
duplicate extra occurrences (all ≤3-word dialogue, deduplicated in prepared
splits) and 1 near-duplicate pair ≥0.8 Jaccard; split separation verified
on fresh builds (leakage passed); Frankenstein eval overlap exact 0 and
near-duplicate pairs ≥0.6 zero against training payloads. Weaknesses
recorded include tiny test splits by chapter count, 37.8–43.3% hapax types,
U+2060 word-joiners retained from extraction, merged blockquote letters
(longest paragraph 2,476 words), dialect suitability, and the standing
semantic-independence limit. No training, tokenizer fitting, frozen-eval
or fixture changes, checkpoint changes, or corpus-record alterations.

## Follow-up: Milestone 55A data-quality remediation design

Investigation/proposal only (`analyze_data_quality.py` →
`data_quality_analysis_55a.json`, decision report
`DATA_QUALITY_REMEDIATION_DESIGN.md`); nothing implemented. Measured
findings: (1) U+2060 word-joiners (520 Pride and Prejudice / 984
Huckleberry Finn) sit almost entirely before em dashes — context-aware
removal proposed for future generations (R1), saving ~1.4–1.9% tokens on
joiner-bearing paragraphs under the legacy tokenizer and recovering 9
paragraphs rejected solely on non-printable ratio; (2) the Milestone 54
"merged blockquote letters" mechanism was misdiagnosed — the current
extractor reproduces ground-truth `<p>`-span segmentation exactly
(2,043 / 2,170 paragraphs, 0 dropped/merged) and the two >1,000-word
paragraphs are authentic single source `<p>`s, so **no extractor change
is proposed** (R2); (3) the quality filter rejects 391 / 825 paragraphs,
mostly short dialogue — merge-adjacent grouping in preparation proposed
(R3, thresholds unchanged; blanket relaxation not recommended). No new
training data; no payload/manifest/register/evidence, frozen-eval,
fixture, or checkpoint changes; no tokenizer fitting or training.
Implementation awaits human approval (Milestone 55B).

## Follow-up: Milestone 55B controlled preparation experiments

Human decisions: **R1 (U+2060) DEFERRED** — versioned policy
`u2060-context-aware-v1` designed (`normalization_policy.py` +
`NORMALIZATION_POLICY.md`, pure/unwired; preserves the 12 intra-word
`⸺⁠shire` cases; originals untouched; any future use requires a new
pinned generation with own manifest/hashes/two-build verification).
**R2 (blockquote) APPROVED as no-change** — weakness closed as
misdiagnosed per Milestone 55A evidence; extractor and the historical
Milestone 54 report preserved unchanged. **R3 (dialogue grouping)
APPROVED FOR EXPERIMENT ONLY** — merge-adjacent grouping implemented in
`prepare_dataset_v1.build_dataset` behind `merge_adjacent=False` default:
unchanged thresholds, file-local groups, per-group provenance sidecar,
and a distinct experiment pipeline name that `verified_splits` rejects,
so the canonical prepared dataset cannot be silently replaced. Measured
experiment (`run_preparation_experiment_55b.py` →
`PREPARATION_EXPERIMENT_55B.md`/`.json`, regenerated byte-identically in
CI): fresh standard builds match both committed rebuild reports;
grouping recovers 388 (Pride and Prejudice; 326 quote-starting) and 821
(Huckleberry Finn; 680 quote-starting) below-filter paragraphs in
context, drops only 3+4 tail paragraphs, paragraph accounting reconciles
exactly, and leakage recounts are clean under both variants. No training,
tokenizer fitting, new acquisitions, or corpus/fixture/eval/checkpoint
changes; the experiment is not the default and awaits explicit human
direction before any tokenizer or training-readiness work.
