# Evidence-recovery checklist

**Status: the active candidate manifest contains 21 records across 17 sources and passes the structural readiness checks.** This checklist covers only unresolved Lin Says and related queue evidence; it does not supersede the approved/excluded/pending classifications in `CANDIDATE_CORPUS_BUILD.md`. Evidence collection does not itself confer rights. Preserve source pins and hashes; keep evaluation data excluded.

## Lin Says — 36 queued records

Queue: `source_review_queues/lin_says_dialogue_pilot.csv`. All 36 entries are pending in the current queue. The previous narrative claiming approval conflicts with the active queue and later audit hold; do not treat that narrative as operative approval.

### Checklist for every queued record

IDs: `buying-souvenirs-with-a-friend`, `buying-souvenirs-with-a-friend-advanced`, `buying-souvenirs-with-a-friend-beginner`; `taking-a-friend-to-a-teahouse`, `taking-a-friend-to-a-teahouse-advanced`, `taking-a-friend-to-a-teahouse-beginner`; `meeting-someone-new`, `meeting-someone-new-advanced`, `meeting-someone-new-beginner`; `small-talk-with-a-neighbor`, `small-talk-with-a-neighbor-advanced`, `small-talk-with-a-neighbor-beginner`; `asking-for-menu-recommendations`, `asking-for-menu-recommendations-advanced`, `asking-for-menu-recommendations-beginner`; `ordering-coffee`, `ordering-coffee-advanced`, `ordering-coffee-beginner`; `asking-a-friend-how-theyve-been`, `asking-a-friend-how-theyve-been-advanced`, `asking-a-friend-how-theyve-been-beginner`; `introducing-yourself-at-a-party`, `introducing-yourself-at-a-party-advanced`, `introducing-yourself-at-a-party-beginner`; `asking-locals-for-tips`, `asking-locals-for-tips-advanced`, `asking-locals-for-tips-beginner`; `checking-in-at-a-hotel`, `checking-in-at-a-hotel-advanced`, `checking-in-at-a-hotel-beginner`; `first-day-at-a-new-job`, `first-day-at-a-new-job-advanced`, `first-day-at-a-new-job-beginner`; `small-talk-at-a-networking-event`, `small-talk-at-a-networking-event-advanced`, `small-talk-at-a-networking-event-beginner`.

For each ID, retain the queue's exact scene hash and complete these fields independently:

- [ ] Authoritative permission/licence evidence for this source and intended training use; verify any third-party contribution or exception.
- [ ] Identifiable reviewer and dated explicit include/exclude decision; do not fill the current placeholder with an invented identity.
- [ ] Attribution obligations and permitted use confirmed and documented.
- [ ] Exact pinned source record retrieved only after the permission gate; compare its bytes/hash with the queue.
- [ ] Prepared text reconstructed from the approved record only; verify the output hash, attribution and no unapproved records.
- [ ] For `checking-in-at-a-hotel`, resolve the previously recorded prepared-text hash mismatch before any use.

### Recoverability assessment

- **Potentially recoverable:** source-declared CC BY 4.0 evidence, pinned repository metadata, record hashes, and exact scene bytes from the pinned JSONL if acquisition is permitted. The present workspace has no scene payloads/prepared text.
- **Requires human/source investigation:** whether the source's licensor had rights to grant the claimed terms for all records; named review confirmation and any excluded IDs; attribution details; record-level exceptions.
- **Not recoverable by inference:** the missing reviewer identity, retroactive approval, or the known mismatched prepared-text hash. A person with direct knowledge must provide/confirm the review record; otherwise leave records pending/excluded. Do not restore text before permissions are established.

## Modern English corpus — per-document inventory required

The pipeline has 17 pinned source specifications. The report's licence labels are repository/source-level evidence, not a per-document approval list. No active candidate document payloads are present locally. The following inventory is the first source-level checklist; each selected file must become its own review record with exact path, revision, SHA-256, licence evidence, attribution, third-party exceptions, and decision.

| Source slug | Pinned repository / revision | Recorded licence | Recoverability and per-file review gap |
| --- | --- | --- | --- |
| `the-turing-way` | `the-turing-way/the-turing-way` @ `abfcc286b9b66694695a81002b88ae1a7b574f39` | CC BY 4.0 | Pinned GitHub files recoverable; enumerate actual selected docs and verify licence/third-party/attribution file by file |
| `gsa-plainlanguage` | `GSA/plainlanguage.gov` @ `fd7694740f19c0ed20ed71c2dd1dc92699e920fa` | CC0-1.0 / US public-domain claim | Files recoverable; document government-authorship/status and any non-government inclusions individually |
| `18f-content-guide` | `18F/content-guide` @ `1b1723d3d5b8f91d92c16487c88b56265dc0ec3a` | CC0-1.0 / US public-domain claim | Files recoverable; confirm exact file scope and any third-party inclusions |
| `18f-methods` | `18F/methods` @ `6628c6f090ff20ad32ae81e25f2743d33e82292d` | CC0-1.0 / US public-domain claim | Files recoverable; confirm exact file scope and any third-party inclusions |
| `18f-ux-guide` | `18F/ux-guide` @ `e6698db059b46f84bc97e600935e334a945b2cc5` | CC0-1.0 / US public-domain claim | Files recoverable; confirm exact file scope and any third-party inclusions |
| `18f-accessibility` | `18F/accessibility` @ `481ba7ff8101e2b48b4de8b31345212215aa1589` | CC0-1.0 / US public-domain claim | Files recoverable; confirm exact file scope and any third-party inclusions |
| `carpentries-instructor` | `carpentries/instructor-training` @ `de88d17a318fe936be9ddadd5d070b496c110f30` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `swcarpentry-shell-novice` | `swcarpentry/shell-novice` @ `d9a25b64b8e71ea4ddfb962eebb60659d2719625` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `swcarpentry-git-novice` | `swcarpentry/git-novice` @ `13568b4aa711cc24ee1373075d0b8a00abf0b453` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `swcarpentry-python-inflammation` | `swcarpentry/python-novice-inflammation` @ `c3708dae3c6db02d0a6b59c8edd8548737413aa2` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `swcarpentry-python-gapminder` | `swcarpentry/python-novice-gapminder` @ `f0a25e447b0eb90672fc63f56ccc06b6f718dee8` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `datacarpentry-python-ecology` | `datacarpentry/python-ecology-lesson` @ `535175e8d5e9dc94a2b75bc3f95fcd0e1aeae313` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `datacarpentry-sql-ecology` | `datacarpentry/sql-ecology-lesson` @ `f04d588e3f2c2bb2169b1b1b3473cd6daaadb317` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `datacarpentry-r-socialsci` | `datacarpentry/r-socialsci` @ `6631734216e6d6d80daf55dcf37de57a7a3c40f5` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `librarycarpentry-overview` | `librarycarpentry/lc-overview` @ `2d0ac2f105e8d41f8569d3b0cdb76e8ed560c2b4` | CC BY 4.0 | Files recoverable; enumerate lessons and verify author/attribution and embedded material individually |
| `google-styleguide` | `google/styleguide` @ `c0dac57f2c52b7ddd228d5ffdf4040436f4d8880` | CC BY 3.0 | Files recoverable; check document-specific scope/credits and confirm attribution requirements for each selected guide file |
| `google-taskmaster` (TM-1/TM-2/TM-4) | `google-research-datasets/Taskmaster` @ `d92cb6af3005f1dc09c39e75e7daf4a04905e00b` | CC BY 4.0 declared in source documentation | Files/conversations may be recoverable at pin; do not infer record-level permissions, privacy/provenance review, or attribution from the repository-level declaration |

**Per-document checklist (repeat for every selected file/record):** exact pinned URL/path and revision; raw payload SHA-256; actual file/record identity; authoritative licence/permission evidence and its scope; permitted training/checkpoint use; attribution and change-notice text; third-party content/embedded asset disposition; completeness and suitability review; identifiable reviewer/date; explicit approved/excluded/pending decision; split assignment proving no overlap with evaluation data.

### Recoverability assessment

- **Technically recoverable:** selected repository files are pinned in GitHub and the existing pipeline already uses those revisions. A deterministic inventory can be generated from the pipeline's exact path filters, then hashes recorded.
- **Requires source-by-source work:** retrieve source licence files/notices at each pin; reconcile per-document notices, copyright holders and embedded assets; identify every selected file produced by the filters; record rights/attribution/suitability separately per file.
- **Requires human determination:** whether evidence is sufficient for intended training use, any unresolved third-party exceptions, document suitability, and each final approval. Existing pipeline labels and earlier model runs cannot substitute.

## Draft content-quality inspection

The current review-only text extraction has a separate quality audit at [`DATA_DRAFT_CONTENT_AUDIT.md`](DATA_DRAFT_CONTENT_AUDIT.md). It found omitted standalone equations, tables, and dangling figure/table references, plus review-note/content mismatches for `m49353` and `m49402`. The audit concludes the draft is not ready for a candidate manifest or training.

## Gate

The active `data_sources_en_candidate.csv` must stay empty until source records pass the existing validator and the project review gate. No training authorization is granted by this checklist. Do not alter validation rules or add evaluation data to training.
