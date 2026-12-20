# Candidate corpus acquisition, classification, and training run

**Build date:** 2026-12-19  
**Status:** isolated research-candidate training completed; not production-approved or deployment-authorized.

## Result summary

- **Approved sources:** 17 distinct datasets/sources; 21 document-level manifest rows.
- **Training text:** 674,321 whitespace-delimited words; 4,108,951 UTF-8 bytes and 4,108,953 token IDs with the current byte tokenizer's BOS/EOS tokens.
- **Category coverage:** all six required categories, including the five previously missing categories.
- **Manifest:** `loelm/data_sources_en_candidate.csv`, SHA-256 `f4c278cc083bb8e40a5d594f91d95bf2cfe59ac82964042a0b08d4d930f68f01`.
- **Training text:** `loelm/data/candidate_training.txt` (ignored local data), SHA-256 `a09994c4f76bcf28fc2c4d9e20d88c419d1729a203ee1e5a21ff228827b46c56`.
- **Readiness:** structural readiness **true**. Build-level numeric mix and split checks also pass. This means ready for an isolated research training run, not deployment.
- **Training run:** completed; checkpoint `loelm/experimental_runs/loelm-en-english-candidate-2026-12-19.pt`, SHA-256 `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`.

## Category distribution

| Category | Words | Share |
| --- | ---: | ---: |
| education | 61,874 | 9.18% |
| general_english | 131,585 | 19.51% |
| history_general_knowledge | 7,551 | 1.12% |
| natural_dialogue | 23,168 | 3.44% |
| question_answer | 54,696 | 8.11% |
| science_technology | 395,447 | 58.64% |
| **Total** | **674,321** | **100%** |

The candidate pilot policy, recorded in `build_verified_english_candidate.py`, requires at least 100,000 words, at least 0.5% for each category, no category over 60%, no source over 45%, and zero exact normalized-paragraph overlap among train/validation/test. All five checks passed. The largest source is The Turing Way at 43.60%; the largest category is science/technology at 58.64%. These are explicit pilot caps, not claims that all categories are equally represented.

## Approved and included sources

Rights/attribution evidence and exact pinned revisions are in the active manifest and the prior source register `MODERN_DATA_SOURCES.md`. CC BY materials retain attribution; CC0 and first-party terms are also recorded per row.

| Source | Primary category/categories | Recorded terms | Pinned revision |
| --- | --- | --- | --- |
| Adeloye Joshua Damilare — Basic English Seed | education | Exact-file project permission; not an open licence | Seed hash `3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af` |
| The Turing Way | science_technology, history_general_knowledge, question_answer | CC BY 4.0 | `abfcc286b9b66694695a81002b88ae1a7b574f39` |
| GSA plainlanguage.gov | general_english, history_general_knowledge | CC0 1.0 / U.S. government public domain | `fd7694740f19c0ed20ed71c2dd1dc92699e920fa` |
| 18F content guide | general_english | CC0 1.0 / U.S. government public domain | `1b1723d3d5b8f91d92c16487c88b56265dc0ec3a` |
| 18F methods | education | CC0 1.0 / U.S. government public domain | `6628c6f090ff20ad32ae81e25f2743d33e82292d` |
| 18F UX guide | general_english | CC0 1.0 / U.S. government public domain | `e6698db059b46f84bc97e600935e334a945b2cc5` |
| 18F accessibility | education | CC0 1.0 / U.S. government public domain | `481ba7ff8101e2b48b4de8b31345212215aa1589` |
| Carpentries instructor training | education | CC BY 4.0 | `de88d17a318fe936be9ddadd5d070b496c110f30` |
| Software Carpentry shell novice | science_technology | CC BY 4.0 | `d9a25b64b8e71ea4ddfb962eebb60659d2719625` |
| Software Carpentry git novice | science_technology | CC BY 4.0 | `13568b4aa711cc24ee1373075d0b8a00abf0b453` |
| Software Carpentry Python inflammation | science_technology | CC BY 4.0 | `c3708dae3c6db02d0a6b59c8edd8548737413aa2` |
| Software Carpentry Python gapminder | science_technology | CC BY 4.0 | `f0a25e447b0eb90672fc63f56ccc06b6f718dee8` |
| Data Carpentry Python ecology | science_technology | CC BY 4.0 | `535175e8d5e9dc94a2b75bc3f95fcd0e1aeae313` |
| Data Carpentry SQL ecology | science_technology | CC BY 4.0 | `f04d588e3f2c2bb2169b1b1b3473cd6daaadb317` |
| Data Carpentry R social science | science_technology | CC BY 4.0 | `6631734216e6d6d80daf55dcf37de57a7a3c40f5` |
| Library Carpentry overview | education | CC BY 4.0 | `2d0ac2f105e8d41f8569d3b0cdb76e8ed560c2b4` |
| Google Taskmaster-1, -2, and -4 | natural_dialogue, question_answer | Release README files explicitly state CC BY 4.0 | `d92cb6af3005f1dc09c39e75e7daf4a04905e00b` |

Taskmaster attribution is retained in the manifest: Taskmaster-1 authors Bill Byrne, Karthik Krishnamoorthi, Chinnadhurai Sankar, Arvind Neelakantan, Amit Dubey, Kyu-Young Kim, and Andy Cedilnik; Taskmaster-2 authors Bill Byrne, Karthik Krishnamoorthi, Saravanan Ganesh, Amit Dubey, Kyu-Young Kim, and Andy Cedilnik; Taskmaster-4 authors Bill Byrne and Saravanan Ganesh. The three release-specific CC BY notices are linked in the manifest notes. The Turing Way and Carpentries attribution obligations are likewise retained.

The Turing Way FAQ tables were extracted as explicit Q/A pairs; Taskmaster conversations containing a user question and assistant reply were classified into question_answer, with the other sampled dialogues classified as natural_dialogue. Classification does not change original authorship.

## Excluded and pending sources

**Excluded (6 source groups):**

- OpenStax materials — CC BY-NC-SA and the explicit instruction to remove all OpenStax materials.
- Pro Git — CC BY-NC-SA, non-commercial restriction.
- Stanford Alpaca and LIMA — CC BY-NC restrictions.
- Google Styleguide — the previously pinned extractor produced no eligible prose documents.
- Google Taskmaster-3 — omitted to avoid a large single-domain movie-ticket slice dominating the mix.
- Assistant-prepared Basic English drafts — no verified training permission; not attributed to Adeloye Joshua Damilare.

**Pending (6 source groups):**

- Lin Says — source terms remain conditional/pending verification; prepared payloads are absent and a prior aggregate hash discrepancy remains.
- OpenAssistant — repository software licence does not establish rights in dataset records.
- SENSUS — document-level rights/content evidence unresolved.
- QASC — the official repository README declares CC BY 4.0, but the data payload is hosted outside the sandbox's permitted hosts and was not acquired or hash-verified.
- Basic English Extension — exact-file authorship/permission is recorded, but the file remains marked draft and is not content-approved.
- Classics collection — underlying-work/jurisdiction verification remains unresolved; no classics text was used in this build.

Evaluation files and third-party sources without sufficient permission remain outside the candidate manifest. No OpenStax source text was reintroduced. All source acquisition and processing used the pinned GitHub revisions documented above; source text and build outputs are stored under ignored `loelm/data/`.

## Validation and split artifacts

- Manifest validation: `python loelm/validate_english_manifest.py --manifest loelm/data_sources_en_candidate.csv` — **passed** (21 records).
- Structural readiness: `python loelm/check_candidate_readiness.py --manifest loelm/data_sources_en_candidate.csv --documents-dir loelm/data/candidate_documents` — **passed**; all files hash-verified, all six categories present, 17 sources.
- Build report: ignored local `loelm/data/candidate_build_report.json`.
- Validation split: 107,603 words; 632,825 byte tokens including BOS/EOS; SHA-256 `f54152a2b5be9fc1824b4a57b998ab0de11c6436bd8c85510b74b0cf8944130f`.
- Held-out source test split: 92,639 words; 541,148 byte tokens including BOS/EOS; SHA-256 `60c71a8f80740a3671471ae4d6daabba7be756816b504bb4f63514474577f48c`. It was not used for training or validation-based selection.
- Contact minimization redacted 33 email and 44 phone strings from training text, 1 email and 24 phone strings from validation, and 2 emails and 29 phone strings from the held-out source test.

## Experimental candidate run

- Warm-start: read-only `loelm/checkpoints/loelm-en-v2.pt`, SHA-256 `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`.
- Configuration: CPU; 64-dimensional, 4-head, 2-layer LoeLM; 128-token context; batch size 4; 5,000 additional steps; 100-step warmup; cosine schedule; learning rate 0.0001; validation every 500 steps over 5 batches.
- Initial validation loss: 2.5955. Best validation loss: 2.1949 at global step 7,000 (5,000 prior steps plus 2,000 additional steps at the best checkpoint).
- Output: `loelm/experimental_runs/loelm-en-english-candidate-2026-12-19.pt`, SHA-256 `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`.
- The checkpoint records `experimental_only=true`, `production_approval=false`, and `deployment_authorized=false`. It must not be loaded for serving. The frozen evaluation files were not run or modified. Independent human response evaluation remains required before deployment consideration; reduced loss alone is not a quality claim.

All source-level decisions are evidence-based classifications, not legal advice. Rights for each included source are limited to the exact pinned revision and documented licence/permission; no user's authorship or permission is applied to unrelated material.
