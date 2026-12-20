# Data-source review: current blockers

**Disposition: no source in this review is cleared for the active candidate manifest.** This is a project evidence audit, not a legal opinion or a substitute for required human review. As part of the evidence-recovery phase, the 12 exact pinned OpenStax CNXML files and the collection XML were retrieved to the Git-ignored `loelm/data/review/openstax_precalculus_pinned/` directory and SHA-256 verified against the queue. They are retained only for review, not approved for training or committed. The active manifest remains header-only; evaluation data and checkpoints were not touched.

## OpenStax Precalculus 2e

- Queue: `source_review_queues/openstax_precalculus_review.csv` — 12 chapter records; all 12 are `pending-human-review`.
- Evidence recovered from pinned revision `eb76b0c595fc7b94bd2dda67eef04f81e4abdcdb`: root `LICENSE` contains CC BY 4.0 text; `collections/precalculus-2e.collection.xml` names the English-language `Precalculus 2e` collection, declares CC BY 4.0, and explicitly lists all 12 queued module IDs. This is source evidence, not an independent rights determination or proof that third-party material is covered.
- All 12 queued CNXML payloads were fetched through the GitHub API at that exact revision. Each matched its queue SHA-256 and byte count; files are local under the ignored review directory. No prepared/training text or active-manifest row was created.
- Structural review found three introduction modules with no sections/examples/exercises (`m49334`, `m49369`, `m49402`); their completeness as standalone training documents needs explicit disposition. The remaining nine contain instructional sections, but all have media figures. Chapter-specific attribution review must resolve image credits, third-party media, and any other embedded rights; `m49348` explicitly credits an image of the Lincoln Memorial, and `m49334` credits two photographs. These are review flags, not automatic legal conclusions.
- Individual chapter decisions are still absent. **Next gate:** a human reviewer must inspect each exact chapter separately and record an explicit `approved` or `excluded` decision, licence scope for the intended use, attribution obligations, third-party material disposition, content completeness/suitability, reviewer identity, date, and evidence. The fail-closed preparation tool must not be run while rows remain pending.

## Lin Says dialogue

- Queue: `source_review_queues/lin_says_dialogue_pilot.csv` — 36 records; all 36 currently say `pending-human-review`. Their acquisition status says source text is not stored locally.
- The queue records a source-declared CC BY 4.0 claim, but its reviewer field is a non-identifiable placeholder and its notes include an eligibility audit hold. The earlier review narrative says records were approved, which conflicts with the current queue and the later fail-closed audit; that historical statement is not sufficient to reinstate approval.
- The 36 prepared text payloads are absent from this checkout. The prior audit records a prepared-text hash mismatch for `checking-in-at-a-hotel`; that record must remain excluded until independently resolved. No payload was restored or reconstructed here.
- **Next gate:** resolve the source grant with document-level evidence and an individually identifiable review record; establish attribution and any applicable third-party terms; reconstruct only the explicitly eligible records from the pinned source if permitted; then verify every source-record and prepared-text hash. Keep every row pending until its evidence and decision are complete.

## Modern English corpus

- `prepare_modern_corpus.py` defines 17 pinned source specifications with repository-level licence labels. The previous reports describe source-level license checks, but the active candidate manifest has no per-document records or text payloads in this checkout.
- The pipeline selects files by path filters from repository snapshots. A repository licence label alone does not prove each selected document is covered, free of third-party exceptions, properly attributable, or suitable for the intended training use. The code's filtering and split reports are not per-document rights approvals.
- **Next gate:** for every exact selected document, create a traceable record of source URL and revision, file identity/hash, applicable licence evidence, permitted use, attribution, third-party exclusions, content/suitability review, reviewer, and date. Preserve document-disjoint evaluation separation. Do not copy prior generated corpora into the active manifest as a substitute for this review.

## Gate result

`data_sources_en_candidate.csv` remains header-only (zero eligible records). The currently available queue evidence does not satisfy the existing document-level safeguards, so no rows were added and no validator rules were changed. Training remains blocked. Existing checkpoints and frozen evaluation datasets remain unchanged and excluded from training.

## Evidence needed to resume

- OpenStax: completed, chapter-by-chapter human review records and authoritative licence/attribution/third-party evidence for each decision.
- Lin Says: authoritative source permission evidence, an identifiable reviewer record, explicit record decisions, and permitted access to the exact pinned approved records for hash-verified reconstruction.
- Modern corpus: exact selected-document inventories and document-level rights, attribution, content, and suitability review records.
