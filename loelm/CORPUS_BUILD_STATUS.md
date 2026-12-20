# English corpus build status (2026-12-19)

## Current candidate

The active `data_sources_en_candidate.csv` contains 21 document-level records across 17 distinct sources, including Joshua's exact-file-approved Basic English education seed and pinned CC0 / CC BY source subsets from the existing source inventory. The final candidate corpus contains **674,321 whitespace-delimited words** and **4,108,953 byte-token IDs** (including BOS/EOS). All six categories are present. Every listed file is locally present and hash-verified. Source and category shares, individual revisions/licences, attribution requirements, and classification decisions are recorded in `CANDIDATE_CORPUS_BUILD.md` and the manifest.

The candidate was prepared from the pinned source set with per-document or per-conversation hash splits. Exact normalized paragraph overlap across train, validation, and held-out candidate test splits is zero. Public email/phone contact strings were redacted from the acquired prose and dialogue. The seed remains unchanged and its exact-file permission record remains intact.

The manifest validator passes; the structural readiness check reports all six categories, 17 sources, and verified local text. The build's measured pilot policy passes: >=100,000 words, every category >=0.5%, no category >60%, no source >45%, and document-disjoint splits. The largest source share is 43.6%; the largest category share is 58.6% science/technology. The full category counts/shares are in the build report.

## Source decisions

- **Approved and included:** 17 distinct sources, as detailed in `CANDIDATE_CORPUS_BUILD.md` and the active manifest. Existing source approvals and pinned licence evidence were reused; no blanket approval is claimed beyond the selected records.
- **Excluded:** non-commercial OpenStax, Pro Git, Stanford Alpaca and LIMA; the source-scope-empty Google Styleguide; Taskmaster-3 (single-domain movie slice); and assistant-prepared drafts without verified training permission.
- **Pending:** Lin Says (conditional source terms and absent/mismatched prepared payloads), OpenAssistant (dataset rights not established by repository software licence), SENSUS (document evidence unresolved), QASC (official CC BY notice found but payload could not be acquired from permitted hosts), Basic English Extension (permission recorded but content remains a draft), and the classics set (underlying-work/jurisdiction checks unresolved).

No OpenStax text was retained or added. Existing Lin Says queue/audit archives remain preserved; the old `checking-in-at-a-hotel` prepared-text hash discrepancy remains unresolved and excluded.

## Training and evaluation

An isolated candidate training run completed with the expanded corpus. It warm-started from `loelm-en-v2.pt` read-only, added 5,000 steps, and wrote `loelm/experimental_runs/loelm-en-english-candidate-2026-12-19.pt`. The best validation loss was 2.1949 at global step 7,000 (initial validation loss 2.5955). The checkpoint carries `experimental_only=true`, `production_approval=false`, and `deployment_authorized=false`; inference guards must continue to reject it. The v2 checkpoint, production checkpoints, and frozen evaluation files were not changed.

The frozen evaluation pilots still require independent human review before any deployment consideration. Loss improvement alone does not establish conversational quality. See `CANDIDATE_CORPUS_BUILD.md` for exact hashes, categories, source attribution, pending/excluded lists, and run configuration.
