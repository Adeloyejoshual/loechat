# Evidence-recovery checklist

**Status: preparation only. No dataset is approved for the active candidate manifest.** This checklist identifies evidence that can be recovered and decisions that must remain with a human reviewer. Evidence collection does not itself confer rights or approve training use. Preserve source pins and hashes; keep evaluation data excluded.

## OpenStax Precalculus 2e — first review set

### Recovered evidence

- [x] Pinned source revision: `eb76b0c595fc7b94bd2dda67eef04f81e4abdcdb`.
- [x] Repository `LICENSE` text at the pinned revision: CC BY 4.0.
- [x] `collections/precalculus-2e.collection.xml`: English (`en`), CC BY 4.0 collection declaration, and explicit listing of all queued module IDs.
- [x] Retrieved 12 exact CNXML files from that pinned revision into Git-ignored `loelm/data/review/openstax_precalculus_pinned/`; every byte count and SHA-256 matches the existing queue.
- [x] Machine-readable structural screening (titles, sections, examples, exercises, figures/media); this is not a quality or rights decision.

The collection declaration and repository licence are useful primary-source evidence. They do not independently establish that the repository licensor controls every embedded image or third-party item, or decide the legal effect for the intended model/checkpoint use.

### Historical approval crosswalk

`SOURCE_ELIGIBILITY_AUDIT.md` records that a separate export supplied earlier marked all 12 IDs `approved`, but also records that each approval was conditional or conflicted with its own notes. The export itself is not present in this repository, so its source-hash fields and original reviewer evidence cannot be independently matched to the pinned payloads. The document IDs/titles do map to the 12 module IDs in the pinned collection and review queue; that is an identity crosswalk, not proof the older decision covered the exact current bytes or intended use.

- `m49334`: prior `permission-granted` label unsupported by a separate grant; exact chapter licence conditional.
- `m49335`: prior `permission-granted` label unsupported; chapter licence and embedded media unresolved.
- `m49337`: exact chapter licence and third-party rights were still conditional/unverified.
- `m49346`, `m49347`, `m49348`, `m49349`, `m49351`, `m49352`, `m49353`, `m49369`, `m49402`: prior `public-domain` labels conflict with the collection's CC BY declaration; chapter/embedded rights and attribution remained unresolved. The audit notes future-dated review dates relative to 2026-12-19.

The historical marks have been preserved in the corresponding queue-row notes, alongside the new hash-verified source evidence. None is treated as an operative approval. All 12 rows remain `pending-human-review`; no historical decision was silently erased or promoted.

A fresh user-submitted review table has now been recorded in the queue's `candidate_review_*` fields for all 12 exact IDs. Reviewer `Adeloye` marked each **approved for candidate review only**, subject to further checks. The source hashes remain unchanged and match the pinned CNXML. No second reviewer identity was supplied. Eleven supplied review dates are `2026-12-20`, future-dated relative to the project date `2026-12-19`; they are recorded as submitted claims, not accepted as completed review dates. These conditional candidate-review decisions do not change final `rights_review_status`, which remains pending until the conditions below are resolved.

### Per-chapter rights decisions — still pending

| ID | Chapter | Payload/hash | Initial content/attribution flag | Required explicit reviewer decision |
| --- | --- | --- | --- | --- |
| `m49334` | Introduction to Polynomial and Rational Functions | Retrieved; hash verified | Intro/splash only (0 sections, examples, exercises); image credits two photographs | `PENDING`: complete/suitable? chapter licence scope? image rights/attribution? include or exclude? |
| `m49335` | Complex Numbers | Retrieved; hash verified | 16 sections; 11 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49337` | Quadratic Functions | Retrieved; hash verified | 16 sections; 25 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49346` | Power Functions and Polynomial Functions | Retrieved; hash verified | 17 sections; 39 media; external image credits need checking | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49347` | Graphs of Polynomial Functions | Retrieved; hash verified | 17 sections; 41 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49348` | Dividing Polynomials | Retrieved; hash verified | 12 sections; 21 media; Lincoln Memorial photo credited to Ron Cogswell/Flickr | `PENDING`: verify credited image and any other third-party material; licence scope, attribution, completeness, include or exclude |
| `m49349` | Zeros of Polynomial Functions | Retrieved; hash verified | 17 sections; 15 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49351` | Rational Functions | Retrieved; hash verified | 21 sections; 43 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49352` | Inverses and Radical Functions | Retrieved; hash verified | 14 sections; 19 media | `PENDING`: licence scope, attribution and third-party media, completeness/suitability, include or exclude |
| `m49353` | Modeling Using Variation | Retrieved; hash verified | 23 sections; 15 media; wording/content issue already flagged in prior audit | `PENDING`: investigate issue; licence scope, attribution and third-party media, completeness, include or exclude |
| `m49369` | Introduction to Trigonometric Functions | Retrieved; hash verified | Intro/splash only (0 sections, examples, exercises); image credit | `PENDING`: complete/suitable? chapter licence scope? image rights/attribution? include or exclude? |
| `m49402` | Introduction to Further Applications of Trigonometry | Retrieved; hash verified | Intro/splash only (0 sections, examples, exercises); media credit and NPS source footnote | `PENDING`: complete/suitable? chapter licence scope? image/footnote rights and attribution? include or exclude? |

For **each** row, record: (1) explicit `approved` or `excluded` outcome; (2) reviewer identity/date; (3) chapter-level evidence for licence scope and intended training/checkpoint use; (4) required attribution and change-notice details; (5) disposition of every embedded/third-party item; (6) completeness and suitability notes; and (7) exact source and prepared-text hashes. Do not infer a decision from the collection licence or another chapter's review. Keep every queue row pending until this is complete. Do not run `prepare_openstax` until the queue has final decisions and passes its existing checks.

### Recoverability assessment

- **Recoverable now:** pinned source payloads, repository licence text, collection metadata, module IDs, byte counts and hashes; all are locally captured in the ignored review folder or existing queue.
- **Requires human/source investigation:** whether each module's contributors could license it, whether the collection declaration reaches every third-party image/media item, exact attribution requirements for such items, intended-use clearance, and whether three intro-only modules are complete enough for training. The collection XML alone cannot answer these.
- **Must not be inferred:** approval of any of the 12 chapters. No decision has been recorded.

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
