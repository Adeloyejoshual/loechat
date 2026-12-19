# LoeLM Version 1: English and French

## Goal
Build a small bilingual research prototype from randomly initialized weights, for a global audience.

## Language balance
Target 50% English and 50% French in training batches. Keep separate validation and test sets and report each language independently.

## Initial source register
The first candidates are Jane Austen's *Pride and Prejudice* (English) and Denis Diderot's *Le neveu de Rameau* (French), sourced from GITenberg mirrors. The authors died in 1817 and 1784 respectively. Their underlying literary works are very old, but copyright and edition rights can vary by jurisdiction. Verify applicable law before using or redistributing the texts, especially for commercial deployment. Preserve attribution and remove Project Gutenberg trademark/license boilerplate from extracted training text; do not use the Project Gutenberg name to market LoeLM.

Project Gutenberg's own terms advise non-US users to check local copyright law and explain that the site trademark is separately protected. See https://www.gutenberg.org/policy/terms_of_use and https://www.gutenberg.org/policy/license.

## Data requirements
- Expand the English corpus only with individual sources whose text and applicable edition rights have been checked for the intended jurisdictions and uses. Prefer CC0/public-domain material or explicit training and commercial permissions; do not infer permission from a website being publicly accessible.
- Keep source, language, encoding, licence, attribution, date and review notes in data_sources.csv.
- Exclude private messages, credentials, customer data and confidential material.
- Inspect downloaded text for boilerplate, OCR errors, language accuracy and duplicates.
- Keep independent evaluation text outside training.
- Do not assume that a dataset's overall label clears every included document.

## Downloader
download_data.py accepts only reviewed direct HTTPS .txt URLs, English/French language codes, approved use values, known encodings, and bounded downloads. ISO-8859-1 is converted to UTF-8. It rejects redirects, HTML/archives, invalid text, unsafe filenames and unknown/non-commercial licence status.

## English corpus expansion (current priority)
The next corpus candidate review is English-only. Common Corpus offers varied books, scientific articles, government documents, and other material with document-level licence information; check the licence record for every selected document rather than treating the collection label as blanket permission. Project Gutenberg can add English books, but its maintainers warn that some licensing metadata may be inaccurate; verify underlying work and edition rights independently, and retain its terms/attribution requirements. Do not ingest either source until per-document provenance and use rights have been reviewed. Start with a deliberately bounded pilot rather than a bulk dump.

For every selected item, preserve source URL/revision, document ID, title/author where available, language, licence, attribution obligations, acquisition date, rights-review notes, content hash, and split. Restrict this training collection to English, deduplicate normalized full documents before paragraph cleanup, preserve each document boundary with a stable marker, and keep whole documents in one split. Report the chosen document/byte limits and the resulting dataset size. Unknown or ambiguous licence records are excluded, not guessed.

The corpus preparation pipelines now emit stable per-document boundary markers, reject duplicate normalized documents before paragraph deduplication, and report per-document content hashes. The classics pipeline also records per-work source/licence metadata from its source manifest; the generic downloader workflow must retain its per-file download report alongside the source CSV. The present classics snapshot and the older `data_sources.csv` are baselines, not the diverse candidate corpus. The required `data_sources_en_candidate.csv` has not yet been created because no pinned, document-level reviewed Common Corpus/Common Pile subset has been selected and staged. Do not use the old manifest as a substitute. See [ENGLISH_CORPUS_SPEC.md](ENGLISH_CORPUS_SPEC.md) for coverage, per-document rights exclusions, and the candidate manifest schema. The v2 candidate workflow is gated and expects that new manifest; train the replacement tokenizer only after the expanded source set has been reviewed and prepared.

## Greeting behavior pilot
The first-party instruction examples now include several warm, concise responses to “Hello”, “Hello there”, and related greetings, for example: “Hello! It's nice to hear from you. How can I help today?” This is training data, not evidence the current model will respond well: the latest local checkpoints still failed the real-prompt smoke test. Evaluate greeting tone and consistency on held-out wording after a future training run.

## Training stages
1. **Pause model training** until the English data collection and meaningful held-out evaluations below are ready; do not repeat the classics-only or synthetic-arithmetic runs.
2. Verify source terms and per-document rights; exclude uncertain records.
3. Inspect and clean English documents separately, then document-deduplicate.
4. Keep whole documents partitioned into independent train/validation/test splits with explicit markers.
5. Report corpus limits, provenance, licences, size, and checksums.
6. Train the new tokenizer from the reviewed training split only.
7. Define document-disjoint tests for English fluency, multi-turn conversation, factuality/uncertainty, and safety; include blinded human review with a predeclared acceptance bar.
8. Only after those gates pass, choose model size/context based on the prepared corpus and available compute, train with validation monitoring, and inspect actual outputs.

See [EVALUATION_AND_DATA_GATES.md](EVALUATION_AND_DATA_GATES.md) for detailed requirements and the current no-deployment decision.

## Limitations
The current model is a small randomly initialized Transformer with a byte-level tokenizer. Unicode encoding does not imply bilingual competence. Meaningful quality requires substantially more diverse data, compute and evaluation.
