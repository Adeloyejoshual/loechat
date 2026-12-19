# English training-data source inventory

**Current decision: no source in this inventory has been promoted to the candidate training manifest.** The review queues are research artifacts only; they do not imply approval. The exact candidate manifest remains intentionally absent.

| Source | Potential role | Evidence and pinned version | Current disposition |
| --- | --- | --- | --- |
| Everyday English Conversations (Lin Says) | Small scripted dialogue/greeting supplement | CC BY 4.0 declared by source; repo revision `1c4a8ddfc5ea28c7b96c9040d1192996e5b0371b`; 1,482 scenes. Queue: `source_review_queues/lin_says_dialogue_pilot.csv` (36 records, six topics × three levels). | **Pending human rights, attribution, suitability and record review.** Scripted learning scenes, not verified spontaneous human dialogue. Text not kept in workspace. |
| OpenStax Precalculus 2e minibook | Small educational math text slice | Collection XML explicitly declares English and CC BY 4.0; repo revision `eb76b0c595fc7b94bd2dda67eef04f81e4abdcdb`. Queue: `source_review_queues/openstax_precalculus_review.csv` (12 chapters). | **Pending human chapter/embedded-content rights review.** Subject-specific math; not general modern English. Text not kept in workspace. |
| SENSUS SFT v1.1 | Small synthetic tutoring fine-tuning supplement, after broad pretraining | Training README/manifest declare CC BY 4.0; repo revision `81b7410668262fdb35f41ce1f0d471d029450287`; training file SHA-256 `901bb013950c832c471fc2f9d3eaf9c912f6084b5655d9a3a4cbd29c472509e4`. Queue: `source_review_queues/sensus_math_tutor_review.csv` (24 records, two per standard). | **Pending human review.** Synthetic grade 4/5 math tutoring only. The repository's evaluation split is excluded from training. Text not kept in workspace. |
| Databricks Dolly 15K | Possible human-written instruction data | Repository revision `e2d664ddf06e0723d818dc56d6c522ead4bd881d`; README says CC BY-SA, but does not specify a version in inspected material; records are separately hosted and were not examined. | **Not approved.** Exact data release, terms/version, individual rows and referenced text need review. See `DIALOGUE_DATA_SOURCE_REVIEW_DOLLY.md`. |
| OpenAssistant | Possible multi-turn human-contributed instruction data | Repository revision `f1e6ed9526f5817531f3ab85441a40b3671ddccb`; code is Apache-2.0, but that is not the dataset's license. Portal terms and filters do not establish a clear public grant for the released records. | **Not approved.** Dataset licence, attribution, privacy and row-level rights remain unresolved. See `CONVERSATION_DATA_SOURCE_REVIEW.md`. |
| Other current OpenStax bundles checked (Biology, Chemistry, introductory statistics, economics, college success, management, nursing, physics) | Potential additional education material | Their English collection metadata inspected during this turn declares CC BY-NC-SA 4.0. | **Exclude from the current candidate path** unless a human reviewer specifically clears the non-commercial/share-alike terms for the intended training and checkpoint use. These rights are not represented by the current approved-use enum. |

## Coverage gaps

Even if every pending row passed human review, these leads would be capped supplements, not a satisfactory broad English training corpus. They do not yet provide an approved, balanced base of modern general prose, accessible science/technology, history/general knowledge, and suitably rights-cleared human instruction/conversation. There are no numeric token-mix targets until actual candidate documents and source-level caps are chosen.

## Required progression

1. Complete independent human rights/provenance/suitability review of specific queued records; record a decision, reviewer, date, exact licence, permitted use, attribution obligation, and reasons for every included or excluded document.
2. Continue sourcing a larger rights-documented general-English base and genuine human instruction/conversation sources. Do not turn source-level claims or public availability into approvals.
3. Only after approved rows exist, acquire pinned text, verify UTF-8 text hashes, run the fail-closed converters/validator, deduplicate and report category/source token shares. Keep all evaluation files and the public SENSUS evaluation split out of training.
4. Freeze and independently review the expanded evaluations before any candidate training dispatch. Preserve v2 as the baseline.
