# LoeLM Alternative Data Acquisition v1

**Decision: acquisition and candidate compilation succeeded; not approved for training or pilot.** We acquired actual payloads from permitted GitHub hosts, pinned repository revisions, recorded payload hashes and licence evidence, built source-linked candidate rows, and created a separate development set. No model training began, no checkpoint was opened or changed, and no Taskmaster data was used. The dataset is still candidate-only pending source-owner/legal review, human quality/privacy review, and evaluation readiness.

## Acquired candidate corpus

| Source | Acquired records | Retained for SFT candidate | Terms evidenced | Role / caveats |
|---|---:|---:|---|---|
| Google CCPE-M | 502 conversations; 11,971 utterances in raw file | **116 conversations**, 2,587 retained source utterances; 1,184 assistant-turn examples, all training | Repository copyright notice by Radlinski, Balog, Byrne and Krishnamoorthi explicitly identifies CC BY 4.0; paid crowd-worker dialogue collection is described in the README. | Genuine multi-turn, human-written preference-elicitation dialogue, but **one narrow movie-preference domain**. 386/502 input conversations have adjacent same-speaker turns and were excluded wholesale; 11 otherwise eligible assistant turns exceeded the 576-token limit. Regex triage found no email/phone patterns. This does not establish crowd-worker consent or clear every movie-name/third-party-content concern independently. |
| SQuAD 1.1 | 87,599 train QA; 10,570 dev QA; 442 train and 48 dev Wikipedia article titles | **81,677 training QA; 9,771 development QA** after context-budget and exact-duplicate/prompt filtering | Official SQuAD website states the downloadable dataset is CC BY-SA 4.0. Data repository code has an MIT LICENSE, which is **not** the dataset licence. Source contexts are Wikipedia excerpts, with question/answer work by crowd workers. | Reading comprehension/extractive QA, not conversational dialogue. Every retained answer is checked as an exact span in its source paragraph; article titles and URLs, paragraph hashes and upstream QA IDs are preserved. Train/dev article title overlap is zero. 6,576 QA candidates exceeded 576 tokens and were excluded. Share-alike obligations require explicit owner approval. |
| NQ-Open (Natural Questions subset) | 87,925 train; 3,610 original-dev queries | **87,923 training QA; 3,610 development QA** | Official NQ-Open README states the Natural Questions data are CC BY-SA 3.0 and requests citation to Kwiatkowski et al. and Lee et al. The original Natural Questions paper describes queries as anonymized, aggregated Google search queries with answers annotated from Wikipedia. | Naturally occurring question wording plus Wikipedia-derived answers; not multi-turn dialogue. Two raw records triggered email/phone-pattern checks and were omitted (their values are not reproduced). Candidate/dev question overlap is zero. Share-alike and real-user-query privacy still need human/owner review. |

**Combined candidate:** 170,784 training examples and 13,381 development examples. Counts after all exact prompt/response duplicate removal: train 1,184 CCPE turns + 81,677 SQuAD + 87,923 NQ-Open; development 9,771 SQuAD + 3,610 NQ-Open. There are **116 independently identified retained CCPE conversations** in training and no CCPE dialogue in development. These counts are not a quality approval or a training authorization.

The SQuAD and NQ-Open source families are absent from the pinned approved pretraining-source manifest and from tokenizer fitting. The acquisition tokenizer was fitted only on eligible CCPE training dialogue (`ccpe_fit.txt`); SQuAD/NQ-Open development examples were therefore not used to fit it. SQuAD development articles are disjoint from SQuAD training articles; NQ-Open follows its official train/dev files, with zero exact normalized question overlap. This is independent of the prior pretraining/tokenizer corpora at source-family level, and independent by article/question group within each SFT source. The source families do occur in both SFT train and development, so this is **not a family-held-out SFT evaluation**. The 40 LoeLM reviewer prompts remain outside the builder; their ignored local file was unavailable in this workspace snapshot, so an exact comparison was not possible here.

## Exact acquisition and provenance records

All payloads were fetched from `github.com`, `codeload.github.com` or `api.github.com` at immutable commits. The hashes below are SHA-256 of the downloaded files; the machine-readable manifest repeats them and attaches per-row source IDs, license terms, attribution, source links and, for SQuAD, Wikipedia article/paragraph provenance.

- CCPE-M, `google-research-datasets/ccpe@2c9cd30f33f3a154b5a27d015333679262ff36f5`
  - `data.json`: `4ff051ea7ea60cf0f480c911c7e2cfed56434e2e2c9ea8965ac5e26365773f0a`
  - README/licence evidence copy: `334e587e68cae97d935bf8a196634571f57f563d72583771bced1d26ac2cb98f`
- SQuAD 1.1, `rajpurkar/SQuAD-explorer@eee5fdbf62f8613a7812b03419e6b29617b74fd1`
  - `train-v1.1.json`: `3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955`
  - `dev-v1.1.json`: `95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9`
  - The repository LICENSE is MIT for the repository software; dataset terms are taken from the official [SQuAD site](https://rajpurkar.github.io/SQuAD-explorer/), which says the dataset download is CC BY-SA 4.0.
- NQ-Open, `google-research-datasets/natural-questions@fb26a3073b1fe636c97302890a27b491d6530130`
  - `NQ-open.train.jsonl`: `0c93aaf13b12f855628489665e4ef85ffb8573ad444646f11f4fabdc57a0aabf`
  - `NQ-open.dev.jsonl`: `f15567f38099f3615f5b8a685c0aef449c11ad90d3da3735e8d1b98115b40616`
  - Official README evidence copy: `8b675521da3fa142ac6bda38c9bcfcc8cff0e2d6128be53a062ed55fb53f7b87`
- Tokenizer fitted only on the CCPE-only corpus (not model weights): vocab 2,048; PAD/BOS/EOS IDs 0/1/2; `ccpe-tokenizer.json` SHA-256 `490f6488b51750f5b0b0af0be25be961f4994746887a3b7fd01ed16add10436c`; exact tokenizer-fit text SHA-256 `26b66d7846d1bb1e6515366ae003ecbba3d740344bc8c39363d0ad445774ade1`.
- Structured JSONL hashes: train `7b2343bad3f7c33b072408c0876608a0bb1e8953c388bff0b6742636f0973c63`; development `84d2ae736be03d9040aa5f9e219e5ce186542c7457b50c63b38d775b70ebba3f`.

The source archive and structured files are generated under ignored `loelm/data/external_acquisition_v1/`; generated corpora are not committed. Rebuild and audit:

```sh
python -m venv .venv
.venv/bin/pip install 'tokenizers>=0.21,<1.0'
PYTHONPATH=loelm .venv/bin/python loelm/acquire_sft_sources_v1.py
PYTHONPATH=loelm .venv/bin/python loelm/fit_sft_tokenizer_v1.py
PYTHONPATH=loelm .venv/bin/python loelm/build_sft_acquisition_v1.py
PYTHONPATH=loelm .venv/bin/python loelm/audit_sft_acquisition_v1.py
```

## Privacy, contributor and content-quality findings

- **CCPE:** source README says the corpus is dialogue between two paid crowd workers. Records carry random conversation IDs, not worker profile fields. Email/phone regex triage flagged zero conversations. However, the corpus has frequent same-role runs (386 conversations, all excluded); before filtering, examples include inconsistent/imperfect wording and some movie fact statements. The retained sample is only movie preference elicitation, not a broad general-chat dataset. Regex checks do not establish consent or comprehensive privacy clearance.
- **NQ-Open:** source authors describe the underlying questions as anonymized and aggregated real Google search queries. Two records matched a crude email/phone pattern and were removed; the remaining prompts still require a privacy review because they originated in real user queries. No user identifiers are retained in the NQ-Open format. The dataset's README is its source licence evidence; no independent legal opinion is made.
- **SQuAD:** article contexts contain third-party Wikipedia content; the official dataset page declares CC BY-SA 4.0. Per-row article title/link and context hash preserve attribution traceability. Exact answer-span consistency and article-level split checks pass. A sampled legal/privacy review is still needed for the underlying text and share-alike implications.
- All SFT candidates are marked `candidate_unreviewed`. No human adjudication has been performed for factuality, answer usefulness, bias, harmful instructions, attribution adequacy, downstream share-alike obligations, or whether CC BY-SA applies to trained weights. There were zero empty or exact duplicate prompt/response pairs after the 109 training and 24 development pair duplicates plus 13 development prompt conflicts were removed. All retained rows fit the 576-token limit without truncating prompt or answer; longest complete input is exactly 576.
- Assistant-response-only loss masking and explicit EOS remain implemented by the existing LoeLM instruction encoder; this acquisition builder does not alter the trainer, run training, or add target tokens to raw answers. The existing trainer should be used for any future candidate run; this dataset is not authorization to run it.

## Other candidate datasets and exact access limitations

| Dataset | Availability/rights evidence | Decision |
|---|---|---|
| **ABCD** (ASAPP) | Actual repository payload acquired from GitHub at `asappresearch/abcd@6b8700ce67c6b37b062dd7a60abc76d7ef832a97`; 8,034 train / 1,004 dev / 1,004 test dialogues. `abcd_v1.1.json.gz` SHA-256 `2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15`; decompressed JSON SHA-256 `005d425e890b30a1cdaf0d29d83b08bb7abf038d90fc4924a12e82228e587789`; repository LICENSE SHA-256 `3ab7e179a7f13027b7bc64293541f0e9beacca3701cade67fb8fce78c2d9317b`. Repo LICENSE is MIT, and README says repository contains code and data, but it does not independently clarify participant-data rights. README describes fictional customer profiles. Raw dialogue has many profile-like identifiers: across turns, email-pattern matches in 2,491 turns, phone-pattern matches in 717 turns, and long account-like strings in 5,976 turns (heuristic counts, not unique real identities). | Quarantined only. Do not admit until rights scope and synthetic-vs-real personal-data status are established and a record-level redaction/quality plan is independently reviewed. Customer-support flows include `action` system turns; these cannot be blindly mapped to assistant speech. |
| **PragmatiCQA** | Actual GitHub payload at `qipeng/PragmatiCQA@0721ffb93d37633d1a6ebca17c3247afc016aea4`; 476 train / 179 validation / 213 test conversations, 6,824 total QA turns, 56 communities. Train/val/test JSONL SHA-256: `3a5dbe2f375cf55bb798e8fe3c388a3bf6996b2b743c87fe4bb1b7b64dd82a1f`, `532665b8697146bf7a81cf6d314bd7c3302dc22002976106ae1afda4d81206fd`, `c5519ae0c3cd7c9458af528add7feb3f360dc70e49eb626e9734e0b99a9ab586`; README SHA-256 `1afb17cf91e96ae990e57d684aab5b19c2e440c499adb79e1cfe5255b8104f03`. Repository states CC BY-SA 4.0. It also says answers are based on scraped Fandom pages and the associated HTML/source corpus is on Google Drive. | Quarantined only. Community/title fields alone do not establish page-level third-party provenance or attribution; source HTML host is not accessible here. Verify Fandom page licences and per-record source mapping before admission. Test split not used in any LoeLM set. |
| **QuAC** | Official site states CC BY-SA 4.0 and 13,594 information-seeking dialogs; train/dev files are linked from `s3.amazonaws.com`. | Not downloaded: S3 host is outside the sandbox’s authorized outbound hosts (GitHub, codeload.github.com, api.github.com, npm registry, PyPI, pythonhosted). It would be a strong conversational QA candidate if an authorized transfer is provided. |
| **Full Natural Questions** | Official Google page says 307,373 train / 7,830 dev plus test; complete files are acquired via `gsutil` from `gs://natural_questions/v1.0` (storage.googleapis.com), CC BY-SA 3.0. | Not downloaded: `storage.googleapis.com` is not an authorized outbound host, and the original corpus is tens of GB. Instead, we acquired NQ-Open official-derived train/dev subset via `api.github.com`. |
| **DailyDialog** | Public dataset card states CC BY-NC-SA 4.0. | Not eligible for unrestricted/commercial use without a separate permission; not acquired. |
| **OASST1 / Dolly-15k** | Both payloads remain hosted on Hugging Face; earlier review found OASST1 labelled Apache-2.0 and Dolly data described as CC BY-SA. | Not acquired: `huggingface.co` is outside authorized outbound hosts. OASST contributor rights / record quality and Dolly share-alike still require review. |
| **Taskmaster-3 and all Taskmaster-derived sources** | Existing concerns remain unresolved. | **Not used** in this candidate, tokenizer fit, or pretraining work. |

The original Natural Questions and QuAC restrictions are host-level network limitations, not an assumption that their datasets are unobtainable everywhere. The downloadable GitHub NQ-Open subset was used as the authorized alternative.

## Contamination and separation audit

Machine-readable audit: `loelm/data/external_acquisition_v1/structured/audit.json`.

- All five retained source payload hashes matched the pinned acquisition manifest.
- SQuAD dev articles vs train articles: **0 overlap**.
- NQ-Open train/dev normalized question overlap: **0**.
- Normalized candidate train/development prompt overlap: **0**.
- CCPE development conversations: **none**; CCPE is training-only after role-quality filtering.
- Development sources (`squad-v1.1`, `nq-open`) vs tokenizer-fit source family (`ccpe-m`): **0 overlap**.
- Development source families vs approved pretraining manifest: **0 overlap**.
- Exact normalized dev text found in available tokenizer-fit corpus: **0 hits**. Exact pretraining-text scan could not run because the ignored local pretraining corpus was not present in this workspace snapshot; source-manifest exclusion was checked instead. This source-ID audit does not detect hidden corpora, paraphrase or semantic exposure.
- The LoeLM 40-prompt reviewer file was not read by the builder and was not available in this workspace snapshot; exact overlap against that file is **not verified** here. Keep it sealed and run a separate read-only overlap check only when the set is available; never ingest it into train or development.

## Readiness and next steps

This is a real increase in source diversity—three candidate source families, 490 SQuAD article sources, 116 conversation groups, and two distinct general-QA collections—but **not sufficient for pilot authorization**. The largest share is QA rather than dialogue; the only retained natural dialogue is narrowly about movie preferences. The development examples are separate articles/questions and excluded from pretraining/tokenizer fitting, but share their dataset families with SFT training. Rights/PII judgments are not independent, CC BY-SA duties need owner review, and the reviewer prompt file could not be checked.

Before any pilot:
1. Obtain explicit owner clearance for CC BY-SA 3.0/4.0 use and possible model/derivative obligations, and review CCPE contributor-rights evidence.
2. Human-review stratified train and development samples across NQ, SQuAD articles and CCPE; manually inspect flagged privacy/quality cases and record dispositions.
3. Secure an independent holdout **conversation** source family for evaluation, e.g. QuAC after authorized transfer, with its family absent from pretraining, tokenizer fitting and SFT training. The current 13,381-row development set is QA-only and same-family SFT holdout, not a conversational-quality test.
4. Make the read-only reviewer-overlap audit against the isolated 40 prompts when their artifact is available; do not expose those prompts to the builder or trainer.
5. Preserve the 576-token setting unless measured evidence requires a change. Re-run source hashes, token lengths, assistant-only mask and EOS checks after any changes. Then request separate explicit pilot authorization.

**No pilot training was started. Existing checkpoints, production data and experimental-only safeguards remain untouched.**