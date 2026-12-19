# English candidate corpus specification for LoeLM v2 improvement

## Status

A **partial, non-trainable seed** is recorded in `data_sources_en_candidate.csv`: 35 individually approved Lin Says scripted-dialogue records, all from `natural_dialogue` and one source. This does **not** satisfy the required six-category coverage or source-diversity requirements below. In the prior preparation workspace, 35 prepared-text payloads matched their manifest hashes; those ignored text files are absent from the current checkout and must be reconstructed from the pinned, already-approved subset before use. The source-specific approved manifest lists 36 records; `checking-in-at-a-hotel` is excluded because the previously retained prepared text did not match its manifest SHA-256. Do not use that record until the pinned source text is re-reviewed/re-prepared and its hash matches.

The validator passing confirms row completeness and declared approvals only; it is not a corpus-balance or legal-review result. Do not start training from this partial seed. The old `data_sources.csv` and classics corpus are baseline material, not a substitute for this broader collection.

No training run should start until all six coverage categories, source caps, rights review, document-disjoint splits, and independent tests are ready. Do not change the v2 architecture during this corpus-first phase.

## Coverage to collect

Give every document one primary category (secondary tags may be recorded in `notes`):

1. `general_english` — clear modern prose and everyday communication.
2. `education` — educational explanations and instructional writing.
3. `science_technology` — accessible science and technology material.
4. `history_general_knowledge` — history and general reference knowledge.
5. `question_answer` — question-and-answer writing with the answer and source context preserved.
6. `natural_dialogue` — naturally written dialogue and conversational English.

The corpus should cover all six categories and avoid allowing any one source, author, or format to dominate. Set numeric mix targets only after the candidate source inventory is reviewed; report category token counts and source-level caps before tokenizer training.

## Rights and provenance: hard exclusion rule

Public availability is not permission to train. Never add a document merely because it can be downloaded.

For each selected document, record a stable ID, source/dataset, immutable revision or document version, canonical source URL, title/author where available, English language, category, exact document-level licence/rights statement, permitted training use, attribution obligation, rights-review status and notes, reviewer and review date, filename, and SHA-256 of the exact UTF-8 text bytes used for training. Put that digest in `content_sha256`; the downloader verifies it after decoding the declared source encoding and normalizing the downloaded file to UTF-8, before saving. Review the work **and edition/translation** for the intended use and jurisdiction. If rights or terms are unclear, exclude the document.

Common Corpus records are a discovery/provenance aid, not blanket clearance; verify the actual licence and permissions per document. Common Pile Project Gutenberg material needs additional caution because its maintainers warn that some licensing metadata may be inaccurate. Independently verify each underlying work, edition/translation, Project Gutenberg terms/trademark obligations, jurisdiction, and intended training use. If that verification cannot be completed, exclude it. Do not copy material from a copyrighted work into training examples without explicit permission.

### Research leads are not approvals

The following Common Pile source documentation is useful for finding candidate records, but none of these aggregates is pre-approved for this corpus:

| Lead | Required document-level checks before considering inclusion |
| --- | --- |
| DOAB / OERCommons | Verify the exact work, English text, rights statement and version in the source record and text; confirm the licence grants the intended training use and satisfy attribution/share-alike conditions. |
| PubMed Central | Check the article's own licence, not merely free-full-text status; capture article/version identifiers and required attribution. Exclude non-commercial/no-derivatives or ambiguous terms unless separately cleared. |
| arXiv | Check the paper's individual licence and version; repository access or a non-exclusive distribution grant is not blanket training permission. Exclude unclear, NC, or ND records. |
| Wikimedia | Verify the page's applicable project terms, revision, source/attribution history, and whether embedded text/media is independently restricted. Do not rely on an export pipeline's supplied licence label or a last-author-only export as rights evidence. |
| Stack Exchange | Do not use aggregate exports without checking question, answer, and comment licences separately and retaining attribution; Common Pile's documented preprocessing limitation checks only question licensing. |
| Project Gutenberg | Independently verify each work and edition/translation, applicable jurisdiction, source rights statement, and Project Gutenberg terms; metadata filters are discovery aids only. |

These are triage instructions, not a source whitelist. Keep a source out of the candidate manifest until actual records have been reviewed and the text is acquired from the canonical source with its immutable version and provenance retained. The Common Pile repository documents its collection code, not blanket rights to the underlying texts.

The candidate manifest validator checks record completeness, English-only status, pinned source revision, the declared approved rights status, supported training-use value, unique IDs/files, and that every listed row is a training document. This validates declarations only; it is **not legal advice or a substitute for a human rights review**.

## Preparation and split discipline

- Keep document-level source/licence rows and download reports with every run.
- Verify document hashes, deduplicate normalized whole documents before paragraph deduplication, and retain stable document-boundary markers.
- Keep the frozen language, conversation, factuality, and safety evaluations outside this corpus, tokenizer training, fine-tuning, and prompt selection. The existing training entry points block paths inside `loelm/evaluation/`.
- Record the exact prepared-corpus SHA-256, manifest SHA-256, source revisions, and category counts. Keep a separate copy of each manifest/run report with the candidate checkpoint.
- Build a coherent document-disjoint training/validation/test policy before training. The human conversation prompts and independent reviewers remain separate from corpus splits.

## Candidate files and current blocker

- Template: `loelm/data_sources_en_candidate.template.csv`.
- Partial manifest: `loelm/data_sources_en_candidate.csv` (35 approved Lin Says records only; validation is not corpus-level readiness).
- Local text files: expected under ignored `loelm/data/candidate_documents/`, but absent from the current checkout; reconstruct from the pinned, already-approved subset and verify hashes before any further preparation.
- Source attribution: `loelm/data_sources_en_candidate.lin_says.ATTRIBUTION.md`.
- Row validator: `python -m loelm.validate_english_manifest --manifest loelm/data_sources_en_candidate.csv`.
- Merge already-approved/prepared source manifests locally with `python -m loelm.merge_english_manifests` (the command verifies each input text hash and will not acquire data).
- Structural readiness check (requires actual local files): `python loelm/check_candidate_readiness.py --manifest loelm/data_sources_en_candidate.csv --documents-dir loelm/data/candidate_documents` (nonzero exit while categories, source diversity, files, or hashes are incomplete).
- Current status: **BLOCKED for training**. The partial manifest has one category and one source, lacks the other five required categories, and lacks reviewed contemporary instruction/QA data. OpenStax, SENSUS, Taskmaster, and EmpatheticDialogues remain pending human rights/suitability review or document-level queueing. Core evaluation files already meet the 30-case pilot target (30 language-quality, 30 multi-turn conversation, 30 factuality, 30 safety); they still need independent human content/coverage review before being treated as validated tests. No candidate was trained; preserve v2.
