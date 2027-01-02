# LoeLM V1 — Dataset Acquisition Plan (Phase 2)

All datasets below were verified against their official Hugging Face dataset cards. **No large-scale downloads or GPU training have been started.**

---

## 1. Legally Usable English Pretraining Datasets

| Dataset | Official Source | License | Language | Approx. Size | Download Method | Intended Use & Restrictions |
| --- | --- | --- | --- | --- | --- | --- |
| **FineWeb-Edu (`sample-10BT`)** | https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu | **ODC-By v1.0** (+ Common Crawl Terms of Use) | English (`en`) | ~28.5 GB for full `sample/10BT` (~10B tokens); single shard `000_00000.parquet` is **2.15 GB** | `datasets.load_dataset("HuggingFaceFW/fineweb-edu", name="sample-10BT", split="train", streaming=True)` or download 1 shard | Primary English educational pretraining corpus. Commercial use permitted with attribution under ODC-By v1.0; subject to Common Crawl ToS. |
| **Simple English Wikipedia (`20231101.simple`)** | https://huggingface.co/datasets/wikimedia/wikipedia/viewer/20231101.simple | **CC BY-SA 3.0 / GFDL** | English (`en`, simple register) | 242k articles (~hundreds of MB uncompressed) | `datasets.load_dataset("wikimedia/wikipedia", "20231101.simple", split="train")` | Clean, readable, general-knowledge English encyclopedic text ideal for a ~10M parameter model. Attribution + ShareAlike apply to redistributed dataset adaptations. |
| **Project Gutenberg English (`sedthh/gutenberg_english`)** *(optional)* | https://huggingface.co/datasets/sedthh/gutenberg_english | Books public domain in US; dataset card MIT | English (`en`) | 37 parquet shards (**10.7 GB** total) | `datasets` / Hugging Face Hub parquet shards | Optional literary diversity. Verify public-domain status for target jurisdictions before commercial redistribution; older prose register may hurt modern chat style if over-weighted. |

---

## 2. Legally Usable Conversational SFT Datasets

| Dataset | Official Source | License | Language | Approx. Size | Download Method | Intended Use & Restrictions |
| --- | --- | --- | --- | --- | --- | --- |
| **OpenAssistant Conversations (`oasst1`)** | https://huggingface.co/datasets/OpenAssistant/oasst1 | Permissive open-source (see repo `LICENSE`; Apache-2.0) | Multilingual — **filter to `lang == "en"` only** | **232 MB** total (`2023-04-12_oasst_ready.trees.jsonl.gz` is 34.1 MB) | `datasets.load_dataset("OpenAssistant/oasst1")` or direct `.jsonl.gz` | Primary multi-turn human-written assistant conversation trees. Use completed trees and filter strictly to English (`en`). |
| **Databricks Dolly 15k (`databricks-dolly-15k`)** | https://huggingface.co/datasets/databricks/databricks-dolly-15k | **CC BY-SA 3.0** | English (`en`) | ~15k human-written instruction/response rows | `datasets.load_dataset("databricks/databricks-dolly-15k")` | Diverse single-turn instruction following (open QA, closed QA, brainstorming, summarization, classification). Academic & commercial use permitted with attribution + ShareAlike. |

No SFT row is accepted on its dataset licence alone, or on its own
`rights_review_status=approved` flag: every accepted conversation needs an
approved permission-register entry binding its stable `document_id` to the
exact record content SHA-256, source dataset, and input file (see §6).

### Reviewed and **NOT** included by default
- **HuggingFaceH4/no_robots** (10k rows, ~22.1 MB): Licensed **CC BY-NC 4.0 (non-commercial use only)**. Excluded by default to keep LoeLM V1 commercially clean unless explicitly approved for non-commercial research only.

---

## 3. Explicitly Excluded Sources
Never download, tokenize, or train on:
- Google Taskmaster (`google-taskmaster`)
- SGD (`Schema-Guided Dialogue`)
- MultiWOZ
- BYU Chit-Chat
- Open Yap 1K
- otoSpeech
- `loelm/corpora/basic_english_extension.txt` and `basic_english_proposed_lessons_review.txt`
- Any unapproved / unresolved-rights / synthetic-API-dependent dataset

Both `loelm/v1/prepare_dataset_v1.py` and `loelm/v1/prepare_sft_dataset_v1.py` enforce these exclusions programmatically via `EXCLUDED_SOURCE_SUBSTRINGS`.

---

## 4. Licensing Distinction: Dataset License vs. Underlying Content Rights

- **FineWeb-Edu (`ODC-By v1.0`)**: The dataset/database compilation is licensed under ODC-By v1.0 (commercial use with attribution). **Underlying web pages** remain governed by their original site authors' copyright and Common Crawl's Terms of Use. ODC-By does not grant copyright over individual third-party web pages.
- **Simple English Wikipedia (`CC BY-SA 3.0 / GFDL`)**: Requires attribution to Wikimedia contributors and ShareAlike if you redistribute adapted text/datasets. Consult legal counsel regarding whether ShareAlike extends to redistributed model weights in your jurisdiction.
- **Project Gutenberg (`sedthh/gutenberg_english`, MIT card)**: The MIT license covers only the dataset packaging/card. **Individual books vary by publication date, edition, and country.** Do not automatically mark every book as public domain; verify per book and target jurisdiction before commercial distribution.
- **Databricks Dolly 15k (`CC BY-SA 3.0`)**: Commercial use is permitted, with attribution to Databricks, Inc. and ShareAlike obligations on redistributed adaptations of the dataset (note: some records include Wikipedia-derived context under CC BY-SA 3.0).
- **OpenAssistant `oasst1` (`Apache-2.0`)**: Permissive open-source license covering crowd-sourced volunteer messages; retain contributor notice/attribution as required by Apache-2.0.

All unverified sources remain `pending_local_extraction` in `loelm/v1/dataset_manifest_v1_template.csv` so `prepare_dataset_v1.py` fails closed until verified locally.

**Acquired and permission-evidenced (this milestone):** Standard Ebooks
*Pride and Prejudice* (Jane Austen, d. 1817, first published 1813) at pinned
commit `91ffbebc…`, acquired by `loelm/v1/acquire_pride_and_prejudice.py`
into `loelm/v1/acquired_dataset/` (61 chapter documents). The upstream
`LICENSE.md` (public-domain source text; edition contributions dedicated
under CC0 1.0), colophon, and production notes are retained byte-for-byte
under `acquired_dataset/evidence/`, and
`acquired_dataset/LICENCE_REVIEW.md` records the human permitted-use
analysis (public-domain term analysis, CC0 edition layer, restrictions,
reviewer). Manifest + register are pinned and two clean rebuilds compare
`match`. This replaces “self-asserted grant” with independently retained
upstream evidence for one real source; it is still not a training decision,
and the five catalog rows above remain unacquired and pending.

**Expansion + independent evaluation (next milestone):** Twain's
*Huckleberry Finn* (d. 1910; American vernacular adventure/satire — a
different author, genre, register, and subject from Austen) was acquired
the same way into `loelm/v1/acquired_dataset/huckleberry-finn/` (43
chapters, `acquire_standard_ebooks.py`, own licence review/pins/rebuild).
Separately, Shelley's *Frankenstein* (1831 text) was acquired **eval-only**
into `loelm/v1/independent_evaluation/` (40 held-out texts + 53
continuations, quarantined from training artifacts by CI) so evaluation
sources are independent of the training corpus. Neither expansion nor the
evaluation design is a training decision; the fixture remains controls-only
and Pride and Prejudice alone was never proof of sufficient training data.

---

## 5. Storage & Google Colab GPU Estimates

*Planning estimates for LoeLM V1 (`~10.18M` params, `vocab=8192`, `ctx=512`, `micro_batch_size=8`, `grad_accum=4`):*

| Component | Recommended Size | Peak Temp/Working Space | Google Drive Persistent |
| --- | --- | --- | --- |
| 1 shard of `FineWeb-Edu sample-10BT` (`000_00000.parquet`) | 2.15 GB | +2.15 GB (copy/extract) | ~2.15 GB (delete after extract to save Drive) |
| Extracted plain-text English corpus (FineWeb-Edu shard 000) | ~1.5–2.2 GB UTF-8 | +1.5 GB (dedup/split temp) | ~2.0 GB |
| `Simple English Wikipedia` (extracted UTF-8, optional second source) | ~0.3–0.5 GB | +0.5 GB | ~0.5 GB |
| SFT (`oasst1` EN + `dolly-15k` JSONL) | ~50–100 MB | +0.1 GB | ~0.1 GB |
| Pretraining checkpoints (`latest.pt` + `best.pt`, incl. AdamW state) | ~125 MB each | +0.13 GB (`.tmp` atomic write) | ~0.25 GB |
| SFT checkpoints (`latest_sft.pt` + `best_sft.pt`) | ~125 MB each | +0.13 GB (`.tmp` atomic write) | ~0.25 GB |
| **Total** | — | **~4–5 GB peak Colab `/content` scratch** | **~5.3 GB persistent Drive** |

### Expected token yield of `FineWeb-Edu sample/10BT/000_00000.parquet`
- Full `sample-10BT` is **28.5 GB** (~10B GPT-2 tokens).
- Shard `000_00000.parquet` is **2.15 GB** (~7.5% of the sample), roughly **~700–750M GPT-2 tokens** raw before LoeLM V1 quality filtering & deduplication.
- Even assuming conservative 40–60% removal, it yields **~300M–450M usable tokens**—exceeding the ~100M–200M token planning target for a ~10M-parameter model.

- **GPU requirement:** Single Google Colab **T4 (16 GB VRAM)** or **L4 (24 GB VRAM)**.

---

## 6. Reproducible Manifest & Evaluation Isolation
- Acquisition manifest template: `loelm/v1/dataset_manifest_v1_template.csv` (records `source_revision`, `remote_archive_sha256`, and extracted `content_sha256` separately).
- Rows start as `rights_review_status=pending_local_extraction` so `prepare_dataset_v1.py` **fails closed** until you verify bytes, compute local `sha256sum` for the extracted `.txt`, fill `content_sha256`, and mark the row `approved` — and additionally record an approved entry for that exact document version in the permission register passed via `--permission-register`. Marking a row (or labelling a licence) never approves it by itself.
- Pinned bytes: canonicalize the reviewed manifest (`reproducible_build.py canonicalize`), pin manifest + register SHA-256 independently, build twice into fresh directories, and confirm a `match` verdict with `reproducible_build.py compare`. The committed small example is `loelm/v1/pinned_dataset/`; full procedure in `REPRODUCIBILITY.md`.
- Both `prepare_dataset_v1.py` and `prepare_sft_dataset_v1.py` reject any input inside `loelm/evaluation/` and check for prompt contamination against `loelm/evaluation/*.jsonl`.
- SFT permission binding: the register binds the **exact parsed record**. Each SFT row needs a stable `document_id`; the register entry's `content_sha256` must equal `record_content_sha256` (SHA-256 of the record's canonical JSON: sorted keys, compact separators, UTF-8), be human-`approved`, and match the row's `source` dataset name and the input file name. Compute the digest **after** finalising each record — any later edit (including to `rights_review_status`) invalidates the binding (`permission_not_in_register`). A row-level `rights_review_status=approved` is necessary but never sufficient. Accepted SFT rows carry `document_id`, `content_sha256`, and `permission_review_ref`, and the schema-2 report records the register SHA-256. For real preparation, additionally require an independently recorded register SHA-256 pin: record it outside Drive at review time and pass `--expected-permission-register-sha256` (never hash the register copy being loaded to obtain it). The pin flag is optional in code — an unpinned run does not verify register integrity — so supplying it is a required operator step, not something the builder can enforce.

---

## 7. Recommended First Dataset to Acquire
**`HuggingFaceFW/fineweb-edu` — `sample/10BT/000_00000.parquet`**
- Revision: `20b2c9f0d743a587e1be1cc836d0ea084fd662d4`
- Remote SHA-256: `b1ba7b2ce4cb5ea6ef42dca40263eabb85f37700d01693a68e9b30a31d78e871`
- Size: `2.15 GB` (single shard, sufficient usable tokens for LoeLM V1 ~10M params).


### Acquisition-only pilot (no training)
On private Colab/Drive, with `pyarrow` installed, run
`python loelm/v1/acquire_fineweb_edu_shard.py --drive-dir /content/drive/MyDrive/loelm_v1 --max-docs 500`.
This **downloads and verifies the entire pinned archive** if not already cached,
then streams selected columns in batches of at most 128 rows. The cap counts input
rows, including rejects, not accepted documents. It does not limit bytes per page.

In a unique immutable generation under `raw_payloads/`, the pilot writes `*_sample_500.utf8pack` (concatenated page
bytes), `*_sample_500_documents.csv` (document boundaries and provenance), and an
acquisition report. Keep all three private; the report contains excerpts. Full
runs use different filenames. Each pending CSV row identifies a page by FineWeb
ID when available or by pinned revision, shard and zero-based Parquet row. Its
`byte_offset`, `byte_length`, and `content_sha256` describe the **exact UTF-8
page bytes**, not a paragraph or the whole pack. `source_url` records the page
URL when present (otherwise blank and not eligible for approval); `archive_url` and `parquet_row` locate the original record.

Review individual pages, underlying rights and language before making a separate
reviewed manifest. Missing language is not inferred to be English. The FineWeb
row in the catalog template is **not** a training manifest. Pass the reviewed
CSV to `prepare_dataset_v1.py --manifest ... --permission-register ... --payload-dir .../raw_payloads`.
Do not concatenate pages into a single manifest document. The builder checks
the hash of each approved page before splitting its paragraphs. Acquisition is
batched; full dataset preparation still retains accepted split text in memory.

Read the stable `*_acquisition_report.json` as the publication pointer: its
`payload_path` and `document_manifest_path` refer to the **same generation**.
Never discover generations by globbing or reading staging directories. An
overwrite switches the pointer by one atomic same-filesystem replace and leaves
old generations available for existing readers. Use private single-writer
storage with atomic rename semantics. After a hard stop, only remove abandoned
staging/unreferenced generations once no reader or reviewed manifest needs them.
A bad pre-existing archive is removed with a hash error; retry to download anew.

For review, copy the generated CSV, keep `file_name` relative to `raw_payloads`,
and retain the licence, pinned archive revision/URL/hash, row, original page URL,
page ID, byte range and page hash. Database licensing is not approval of the
page. For eligible rows document the review basis in `page_rights_evidence` and
explicitly approve **both** `page_rights_review_status` and `rights_review_status`.
Leave all unresolved pages pending. Keep the reviewed manifest private and
independently record the preparation report digest before training.

The `page_rights_evidence` CSV cell must contain a JSON object with three string
fields: `review_ref` (e.g. `review:editorial/R-1042`), `document_id`, and
`content_sha256` (the lowercase digest). The latter two must match the page row.
The reference names a register and entry (letters, digits, `.`, `_`, `-`).
Keep that record in the human permission register
(`loelm/v1/permission_register.py` schema: source identity, exact page
identity, licence/permission basis, evidence location, reviewer, date, and
human verification status) and pass the register file to the builder with
`--permission-register`. The builder now requires an approved register entry
for the exact `document_id` + `content_sha256` whose `review_ref` matches the
evidence JSON; a licence label or free-text assertion is not a record and
never approves a page by itself. The builder validates the locator and
binding; it cannot establish that a permission is legally sufficient. That
remains the human reviewer's responsibility. Pin the reviewed CSV (and the
register) before placing them on Drive; the notebook requires those pins and
records the reviewed builder's report digest. See `REPRODUCIBILITY.md` for
canonical manifest bytes and the two-build comparison, and
`DATASET_REPRODUCIBILITY_AUDIT.md` for the gap audit behind these rules.
