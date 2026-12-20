# English candidate corpus specification for LoeLM v2 improvement

## Status

The active `data_sources_en_candidate.csv` now contains 21 document-level records across 17 distinct sources. The prepared corpus has 674,321 words and covers all six categories; source-level licence, attribution, and hash records are retained in the manifest and `CANDIDATE_CORPUS_BUILD.md`. The existing validator and structural readiness check pass, and source/category caps plus exact train/validation/test paragraph-disjointness checks pass under the pilot policy documented in the build report. Assistant-prepared drafts, the unreviewed Basic English Extension, unresolved Lin Says records, OpenAssistant, and other uncertain sources remain outside the active manifest. See `SOURCE_ELIGIBILITY_AUDIT.md` and `CANDIDATE_CORPUS_BUILD.md` for classifications and run status.

Passing the validator confirms record completeness and declared evidence only; it is not legal advice or a model-quality result. A separate research candidate has been trained under `loelm/experimental_runs/`; deployment remains blocked pending independent human evaluation of model responses. The existing v2 and production checkpoints are unchanged.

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
- Active candidate manifest: `loelm/data_sources_en_candidate.csv` (21 rows, 17 distinct sources; all text locally prepared and hash-verified). Prior candidate records are preserved in `loelm/audit_archive/data_sources_en_candidate_pre_eligibility_audit.csv`.
- Local source text and splits: stored under ignored `loelm/data/`; reproduce with `prepare_modern_corpus.py --download` and `build_verified_english_candidate.py`, then verify hashes before training.
- Source attribution: `loelm/data_sources_en_candidate.lin_says.ATTRIBUTION.md`.
- Row validator: `python -m loelm.validate_english_manifest --manifest loelm/data_sources_en_candidate.csv`.
- Merge already-approved/prepared source manifests locally with `python -m loelm.merge_english_manifests` (the command verifies each input text hash and will not acquire data).
- Structural readiness check (requires actual local files): `python loelm/check_candidate_readiness.py --manifest loelm/data_sources_en_candidate.csv --documents-dir loelm/data/candidate_documents` (nonzero exit while categories, source diversity, files, or hashes are incomplete).
- Current status: **candidate-training gate passed** for the isolated research run (all six categories; 17 sources; source/content hashes verified; numeric mix and split checks recorded). A 5,000-step warm-start candidate is in `loelm/experimental_runs/`, marked experimental-only. Deployment remains blocked: the frozen evaluation files are unchanged and still need independent human review before any deployment consideration. Preserve v2 and production checkpoints.
