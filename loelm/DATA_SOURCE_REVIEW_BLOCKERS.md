# Data-source review: current decisions

**Current disposition:** the active candidate manifest has 21 document-level records across 17 distinct source datasets. Approved-source evidence, per-source licence/attribution notes, exact revisions, and local hashes are recorded in `data_sources_en_candidate.csv` and `CANDIDATE_CORPUS_BUILD.md`. The earlier one-document and empty-manifest results below are historical and superseded by the candidate build. This remains an automated evidence classification and not legal advice.

## Included source scope

The candidate reuses the pinned source set previously catalogued in `MODERN_DATA_SOURCES.md`: first-party Basic English Seed; GSA/18F CC0 or U.S. public-domain text; CC BY 4.0 Carpentries materials; The Turing Way CC BY 4.0 content; and the scoped Google Taskmaster-1/-2/-4 releases with explicit release README CC BY 4.0 notices. Source revisions, licence links, attribution details, category assignment, prepared-text hashes, and train/validation/test artifacts are recorded in the active manifest and build report. Taskmaster-3 is excluded to avoid single-domain movie-ticket dominance. Public email and phone contact strings were redacted from acquired prose and dialogue.

The manifest validator checks record structure and declared evidence only. It does not independently adjudicate legal meaning or prove that licences cover third-party excerpts, publicity/privacy rights, or downstream model outputs. CC BY attributions and project permission scope are retained; where the source evidence does not establish intended use or the specific payload, the source remains pending or excluded as listed below.

## Lin Says dialogue — pending

- Queue: `source_review_queues/lin_says_dialogue_pilot.csv` — 36 records, all pending-human-review in the pinned queue.
- The declared CC BY 4.0 grant is marked pending verification; the earlier reviewer placeholder is not individually identifiable.
- Prepared text payloads are absent from this checkout. The prior audit records a prepared-text hash mismatch for `checking-in-at-a-hotel`.
- Keep all Lin Says rows outside the active manifest until the exact eligible records and hashes can be reconstructed from the pinned source with adequate source-specific evidence. Archived candidate flags do not reinstate approval.

## Other pending source groups

- OpenAssistant: repository software licence is not a data licence; dataset-record rights remain unresolved.
- SENSUS: document-level rights/content evidence remains unresolved.
- QASC: the official source README declares CC BY 4.0, but the payload is hosted outside permitted network hosts and was not acquired or hash-verified.
- Basic English Extension: exact-file authorship and project permission are recorded, but the file remains marked draft and is not in the candidate corpus.
- Classics collection: underlying work/edition jurisdiction verification remains incomplete; no classics text was included.

## Excluded source groups

- OpenStax: removed as explicitly requested; source terms are non-commercial.
- Pro Git, Stanford Alpaca, and LIMA: non-commercial terms.
- Google Styleguide at the pinned extraction scope: no eligible prose documents were returned by the existing extractor.
- Taskmaster-3: intentionally omitted from the scoped licensed subset due to its large single-domain movie-ticket mix.
- Assistant-prepared Basic English review drafts: authorship/permission are unverified and they are not attributed to Adeloye Joshua Damilare.

## Readiness and training status

The current candidate manifest passes the unchanged row validator. The structural readiness check passes all categories, source count, local file presence, and content-hash checks. The additional build policy checks also pass: at least 100,000 words, each category at least 0.5%, no category above 60%, no source above 45%, and zero exact paragraph overlap across train/validation/test. See `CANDIDATE_CORPUS_BUILD.md` for counts and hashes.

An isolated 5,000-additional-step candidate training run completed from a read-only warm start of v2. Its output is experimental-only and cannot be served. `loelm-en-v2.pt`, production checkpoints, and frozen evaluation files remain unchanged. Independent human review of model responses is still a deployment gate; loss reduction alone does not establish conversation quality.
