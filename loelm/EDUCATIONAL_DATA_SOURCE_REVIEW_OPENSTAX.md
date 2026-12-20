# Educational-text source review: OpenStax Precalculus 2e snapshot

**Status: candidate educational source; 12 chapters queued for human review, none approved for training.**

## Repository evidence inspected

- Repository: <https://github.com/openstax/minibook>
- Pinned revision: `eb76b0c595fc7b94bd2dda67eef04f81e4abdcdb`, branch `osbooks-college-algebra-bundle`.
- This repository is an OpenStax example minibook bundle, not the full canonical textbook release. Its `README.md` says it is generated from OpenStax source material.
- The Precalculus 2e collection metadata explicitly sets language `en` and license URL to Creative Commons Attribution 4.0 (CC BY 4.0). The individual module files include stable document IDs/titles. The repository API reports CC-BY-4.0 for the bundle, but rights still need review at chapter and embedded-content level.
- The checked-in text is educational math exposition, not general everyday English or conversation. It could be one capped education slice, not a broad English corpus.
- 12 module records are listed in `loelm/source_review_queues/openstax_precalculus_review.csv` with pinned source URLs, per-file SHA-256, and pinned Git tree byte sizes. The 12 exact CNXML payloads and collection XML were later retrieved at the same pinned revision into the Git-ignored review-only directory `loelm/data/review/openstax_precalculus_pinned/`; all chapter hashes and byte counts match the queue. These files are for source review only, are not prepared training text, and have not been used for training.

## Human review required

The user said they can review this queue; no approval has been given yet. For each module row, verify the exact document and collection licence scope, author/copyright and attribution statement, whether text excerpts or embedded items have separate rights, applicability to model training and any eventual checkpoint distribution, and English/readability/suitability. Preserve attribution and CC BY 4.0 notices as required. Fill `reviewed_license`, `permitted_use`, `attribution_required`, `rights_review_status`, `rights_reviewed_by`, `rights_reviewed_on`, and `rights_review_notes` only after review. Use one of the validator's permitted-use values (`commercial`, `permission-granted`, or `public-domain`) only if the reviewer has confirmed it for the intended use. If third-party content cannot be separated or cleared, exclude that chapter and record why.

## Fail-closed preparation after human review

`loelm.prepare_openstax` is ready to process the queue after every row has a final `approved` or `excluded` decision and the required human-review fields. It refuses to fetch any chapter while a row remains pending; it fetches only approved chapter files through the GitHub API, verifies each pinned source-file SHA-256, extracts CNXML title/paragraph text, and writes an OpenStax-specific manifest under the caller's chosen output paths. It does not make rights decisions. The converted text still requires quality review (especially equations/tables/media), then manifest validation and document-level attribution checks. Do not run it until you have completed the queue.

Example after review (output is ignored local data):

```sh
python -m loelm.prepare_openstax \
  --review-queue loelm/source_review_queues/openstax_precalculus_review.csv \
  --output-dir loelm/data/openstax_precalculus_approved \
  --manifest loelm/data_sources_en_candidate.openstax.csv
```

## Dataset status

This provides a possible education category alongside the Lin Says scripted dialogue slice. The active eligible candidate manifest is currently header-only after the fail-closed source eligibility audit; the previous 35-row Lin Says file is archived as ineligible pending evidence and text reconstruction. No general-English, history/general-knowledge, science/technology, or question-answer category is approved. The repository OpenStax queue remains pending; the pinned review payloads are present only under the ignored review directory, and no prepared training corpus was created. The conversation source queues remain pending at file-level/record-level stages. No training was started; v2 remains unchanged.
