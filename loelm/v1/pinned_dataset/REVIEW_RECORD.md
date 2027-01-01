# Pinned dataset — human review & verification record

Record of the acquisition/permission-verification milestone for the small
pinned first-party dataset in this directory. This record documents what was
reviewed and independently re-verified; it is **not** a training run, and no
tokenizer fitting, pretraining, or SFT has been started from this dataset.

A passing gate or test suite proves the controls work. It does **not** prove
that these texts are suitable training data at any meaningful scale, and
permission beyond the recorded first-party grant below is a human decision,
not a code outcome.

## Independent pins (recorded outside the files they pin)

- Manifest SHA-256 (`source_manifest.csv`):
  `d9976c559575e743cca6275924c1484e5af642881f03105a27c5b51a3b481b0b`
- Permission-register SHA-256 (`permission_register.csv`):
  `1d8d3f11ee99ebae2ddc73a2172d32dd7096aeca50169f13edb37078b4368990`
- Both are also recorded in `source_manifest.pin.json`; the test suite
  (`PinnedDatasetArtifactTests`) re-hashes the committed bytes against them
  on every run and fails if either differs. Do not regenerate pins from a
  suspect copy.

## Permission evidence reviewed — every proposed source

The only sources proposed and included in this milestone are the 20
first-party payloads below. For each one the register entry was checked
against the actual evidence, not a dataset-level licence label:

- `human_verification_status=approved`, reviewer
  **Adeloye Joshua Damilare** (repository owner), reviewed **2027-01-01** —
  the same reviewer/date on all 20 entries.
- `licence_basis` (identical on all entries): “First-party authorship;
  permission granted for LoeLM training and redistribution with attribution
  in this repository” — see `PERMISSION_BASIS.md`, which every entry cites as
  `evidence_location` and which exists in the repository.
- `PERMISSION_BASIS.md` is the inspectable grant record itself
  (version-controlled, merged in PR #47). Its scope section explicitly
  grants copying, storing/archiving, modifying for dataset preparation,
  preparing datasets, the intended future training use, and redistribution
  with attribution — for exactly these 20 texts, with no other rights
  implied. CI asserts each of those operations is named in the record.
- `dataset_name=loelm-v1-pinned-first-party`, `source_revision=first-party-in-repo`,
  and a `source_url` naming the payload's repository path.
- Exact content binding: each entry's `content_sha256` equals the SHA-256 of
  the payload bytes **and** the matching `source_manifest.csv` row
  (recomputed mechanically in this milestone and in CI). Changing one byte
  invalidates the binding and preparation fails closed.

| # | document_id | file_name | review_ref | content_sha256 (truncated) | status |
| --- | --- | --- | --- | --- | --- |
| 1 | `loelm-v1-pinned:bicycle-care` | `bicycle-care.txt` | `review:pinned-dataset/R-0001` | `db0e5ea369a2…` | approved |
| 2 | `loelm-v1-pinned:caring-for-teeth` | `caring-for-teeth.txt` | `review:pinned-dataset/R-0002` | `f1c3fbd64980…` | approved |
| 3 | `loelm-v1-pinned:clean-drinking-water` | `clean-drinking-water.txt` | `review:pinned-dataset/R-0003` | `efacf2686312…` | approved |
| 4 | `loelm-v1-pinned:cooking-safely` | `cooking-safely.txt` | `review:pinned-dataset/R-0004` | `04f6151f2ef1…` | approved |
| 5 | `loelm-v1-pinned:good-sleep` | `good-sleep.txt` | `review:pinned-dataset/R-0005` | `ca4220a48631…` | approved |
| 6 | `loelm-v1-pinned:hand-washing` | `hand-washing.txt` | `review:pinned-dataset/R-0006` | `e464653776b1…` | approved |
| 7 | `loelm-v1-pinned:healthy-food` | `healthy-food.txt` | `review:pinned-dataset/R-0007` | `6b1df39eb6b2…` | approved |
| 8 | `loelm-v1-pinned:helping-neighbours` | `helping-neighbours.txt` | `review:pinned-dataset/R-0008` | `7b8ea537eaf6…` | approved |
| 9 | `loelm-v1-pinned:home-fire-safety` | `home-fire-safety.txt` | `review:pinned-dataset/R-0009` | `fd692ae911d5…` | approved |
| 10 | `loelm-v1-pinned:keeping-the-town-clean` | `keeping-the-town-clean.txt` | `review:pinned-dataset/R-0010` | `04309ee23337…` | approved |
| 11 | `loelm-v1-pinned:planting-vegetables` | `planting-vegetables.txt` | `review:pinned-dataset/R-0011` | `5c8cbb796900…` | approved |
| 12 | `loelm-v1-pinned:polite-conversation` | `polite-conversation.txt` | `review:pinned-dataset/R-0012` | `2a42533d9d82…` | approved |
| 13 | `loelm-v1-pinned:reading-practice` | `reading-practice.txt` | `review:pinned-dataset/R-0013` | `ffe8ff1432fd…` | approved |
| 14 | `loelm-v1-pinned:road-safety` | `road-safety.txt` | `review:pinned-dataset/R-0014` | `57b20be9f260…` | approved |
| 15 | `loelm-v1-pinned:saving-money` | `saving-money.txt` | `review:pinned-dataset/R-0015` | `1b8de44e8457…` | approved |
| 16 | `loelm-v1-pinned:seasons-and-weather` | `seasons-and-weather.txt` | `review:pinned-dataset/R-0016` | `c29263055fc2…` | approved |
| 17 | `loelm-v1-pinned:trees-and-shade` | `trees-and-shade.txt` | `review:pinned-dataset/R-0017` | `fd5e08b73e50…` | approved |
| 18 | `loelm-v1-pinned:using-the-library` | `using-the-library.txt` | `review:pinned-dataset/R-0018` | `5bcbc7b04ee2…` | approved |
| 19 | `loelm-v1-pinned:walking-every-day` | `walking-every-day.txt` | `review:pinned-dataset/R-0019` | `3c4efa57ad93…` | approved |
| 20 | `loelm-v1-pinned:writing-a-letter` | `writing-a-letter.txt` | `review:pinned-dataset/R-0020` | `c40dc228ccdb…` | approved |

Full 64-hex digests are in `permission_register.csv` and
`source_manifest.csv`; truncated prefixes above are for reading only.

### External catalog sources — reviewed and explicitly NOT included

These rows in `loelm/v1/dataset_manifest_v1_template.csv` remain
`pending_local_extraction`. They were reviewed as *proposals* only: no
bytes were downloaded, extracted, pinned, or approved in this milestone, and
their dataset-level licence labels approve nothing by themselves.

| dataset_name | intended_use | disposition |
| --- | --- | --- |
| `fineweb-edu-sample-10bt-shard-000` | pretraining | Not acquired. Requires per-page language/rights review of generated `*_documents.csv` rows before any approval. |
| `simple-english-wikipedia-20231101` | pretraining | Not acquired. Requires exact-revision pin and extracted-byte hashes at acquisition time. |
| `gutenberg-english-public-domain` | pretraining | Not acquired. Requires per-book, per-jurisdiction public-domain checks; “public domain” is not assumed. |
| `openassistant-oasst1-en` | sft | Not acquired. Requires English-only completed-tree filtering and pinned archive/extraction hashes. |
| `databricks-dolly-15k` | sft | Not acquired. Requires pinned revision and per-record extraction hashes; ShareAlike obligations apply. |

## Independent rebuild (performed for this milestone)

Two fresh builds from the committed pinned inputs (manifest + register pins
verified before building), then `compare` — verdict **`match`**, identical
to the committed `rebuild_report.json`:

| split | documents | paragraphs | bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| train | 16 | 32 | 6,685 | `e950134b6612ea87706418a6e93ba0ff7a3ad2b921790e1122ba568cbed86a3c` |
| validation | 2 | 4 | 816 | `cfeb20a99ca16760ad2ea1e087c285328e017d4b0dffa4fea2dba0dffb5f7418` |
| test | 2 | 4 | 801 | `2b252c92d8d4ad41d292ae29b17eec6587d19a971fe68b1b4bbb096361572080` |

Re-running the pin tool also regenerates `source_manifest.csv` and the pin
record byte-for-byte (asserted in CI). The prepared splits are disjoint at
both document-ID and normalized-paragraph level.

## Quality, English coverage, and evaluation separation (mechanical screen)

- Size: 20 documents, 40 paragraphs (2 per document), 8,285 bytes,
  ~1,370 words. Deliberately tiny — a controls fixture, not a corpus.
- Encoding/language: every payload decodes as strict UTF-8, is pure ASCII,
  is declared `language_code=en`, and passes the builder's English quality
  filter. No duplicate normalized paragraphs across documents.
- Evaluation separation: payloads live outside `loelm/evaluation/`; **zero**
  of the 40 payload paragraphs matches any of the 420 normalized strings in
  `loelm/evaluation/*.jsonl`; the builder additionally refuses inputs inside
  the evaluation/experimental trees.
- Token-level proximity screen (informational): the highest token-Jaccard
  similarity between any payload paragraph and any evaluation string is
  **0.22** (`writing-a-letter.txt` vs `greetings.jsonl`), and no pair of the
  16,800 combinations reaches 0.30.
- **Limit of these checks:** zero exact/normalized overlap — and even low
  token similarity — does **not** establish that the evaluation set is free
  from broader semantic or source contamination. Paraphrased, translated,
  summarized, or topically derived evaluation items could evade string and
  token checks entirely, as could contamination at the level of the sources
  both sets were drawn from. Establishing evaluation independence requires
  human/source-level review of how each evaluation item was produced, which
  these mechanical screens do not replace.
- These are mechanical screens. They say nothing about literary quality,
  factual accuracy, or suitability for training beyond the controls above.

## Limitations and explicit non-conclusions

- Corpus is far too small and stylistically narrow (simple first-party
  instructional English) to train a useful model; “reproducible” is not
  “training-ready.”
- Permission covers the exact pinned bytes of these 20 first-party texts,
  with attribution to the LoeLM contributors. It covers no external source,
  no edited variant, and no future version.
- There is no pinned SFT dataset yet; the SFT register gate (PR #48) exists,
  but no conversation has been permission-reviewed and pinned under it.
- Protected checkpoints were not touched (SHA-256 re-verified:
  `loelm-en-v2.pt` `ea85e22d…19b2d`, `loelm-en-first.pt` `ba039bc6…e0dff`).
- Next step before any training milestone: acquire a real source through
  the reviewed-manifest + register + pin procedure in
  `../REPRODUCIBILITY.md` and `../DATASET_ACQUISITION.md`, with per-document
  human permission review — then re-run this record's checks on that dataset.
