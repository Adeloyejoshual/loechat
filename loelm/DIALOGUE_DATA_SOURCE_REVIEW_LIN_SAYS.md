# Dialogue-data source review: Everyday English Conversations (Lin Says)

**Status: a human reviewer confirmed the 36 queued records eligible for a supplemental training slice on 2026-12-19. This is not a complete English training corpus.**

## What the source claims and what was checked

- Repository: <https://github.com/lin-says/everyday-english-conversations>
- Pinned repository revision: `1c4a8ddfc5ea28c7b96c9040d1192996e5b0371b`
- Dataset README describes 1,482 short, scenario-based English conversations, 11,849 lines, three proficiency levels and six topics. It says every conversation was written for the Lin Says product and calls them real-life scenes.
- The repository includes a full CC BY 4.0 license text and marks the collection “Free to use under CC BY 4.0.” The user confirmed via Arena that they reviewed the queued records' source, rights, attribution, and intended training use, and approved eligible records. The approval was recorded on 2026-12-19; no personal reviewer name or excluded IDs were supplied, so the queue records the reviewer as “Human reviewer via Arena (name not provided)” and notes that no exceptions were specified.
- The data is scripted educational dialogue written for the platform, not verified transcripts of naturally occurring human conversations. It may be useful only as a capped conversational/phrase-learning supplement, not as a substitute for broad modern-English text or genuinely spontaneous dialogue.
- The pinned `data/scenes.jsonl` Git blob is `d8441a4e66519edde2f165cc470f2b24f625d796` (12,665,703 bytes; SHA-256 of the raw file: `4395e906ec28295db7f05abdeee2ee022828bdd344fc57da667dd90a25a44acc`). The record structure contains scene IDs, level/topic, per-line speaker and English text, translations, and canonical scene URLs. Metadata and selected record hashes were inspected; source text was not saved in the workspace or used for training.

## Balanced record set and human approval

`loelm/source_review_queues/lin_says_dialogue_pilot.csv` lists **36 specific conversation records**: two scene families per each of the source's six topics (`daily`, `food`, `social`, `travel`, `work`, `china`), across beginner/intermediate/advanced versions. Each row pins the repository revision and records a per-record SHA-256, scene URL, exact reviewed CC BY 4.0 declaration and approval fields. This balances the *review sample* across the source's topics and levels; it does not establish a final corpus mix.

The user explicitly confirmed human review and approval for eligible queued records. No excluded record IDs were supplied, so all 36 rows are recorded as approved; the reviewer name was not provided. The approval fields and notes are preserved in the queue. The queue remains metadata-only—the source text was not yet stored in the workspace at the time of the review.

A fail-closed exporter is available as `loelm.prepare_lin_says_dialogue`. It refuses to write anything unless every queued row has `rights_review_status=approved`, reviewer/date/notes, an exact reviewed licence, permitted-use declaration, attribution decision, and matching record/source-file SHA-256. By default it requires the full pinned JSONL file hash. To avoid retaining unreviewed records from the larger source file, it also supports a filtered JSONL containing exactly the approved queue IDs; each original record's bytes are still verified by its pinned record SHA-256, and extra/missing IDs are rejected.

Full-source mode:

```sh
python -m loelm.prepare_lin_says_dialogue \
  --source-jsonl /path/to/pinned/data/scenes.jsonl \
  --review-queue loelm/source_review_queues/lin_says_dialogue_pilot.csv \
  --output-dir loelm/data/raw/en/lin_says \
  --manifest loelm/data_sources_en_candidate.lin_says.csv
```

Filtered, approved-only mode:

```sh
python -m loelm.prepare_lin_says_dialogue \
  --source-jsonl /path/to/approved-only-scenes.jsonl \
  --review-queue loelm/source_review_queues/lin_says_dialogue_pilot.csv \
  --output-dir loelm/data/raw/en/lin_says \
  --manifest loelm/data_sources_en_candidate.lin_says.csv \
  --allow-filtered-source
```

The 36 records were previously exported and prepared in the earlier workspace. The source-specific manifest is `loelm/data_sources_en_candidate.lin_says.csv` (SHA-256 `9193cddec405e07b066374021e940c7ec191d326a461e6c101c3a39054e6df7e`). The earlier `loelm/prepare_data` run produced a 36-document, 291-utterance dialogue pilot with 0 duplicate documents and 1 repeated paragraph removed; prepared text SHA-256 was `9aec2b34c1f7d3d2c1f98f8e8e8ec74e77e3c5c924592a6ba3a6a6fbc7782011`. The ignored text artifacts are absent from the current checkout and must be reconstructed from only the approved records before use. Attribution obligations are recorded in `loelm/data_sources_en_candidate.lin_says.ATTRIBUTION.md`.

The result is only a supplemental dialogue slice, not a complete corpus and not a reason to dispatch training by itself. Preserve attribution and do not train until the wider corpus and frozen-test review gates are also satisfied.

### Automated record-integrity and format screen

Against the pinned source blob and the exact 36 queued IDs, the source-file and per-record hashes matched; all 36 IDs were present and English fields/speakers were nonempty. The sample contains 291 English utterance lines across 36 records (six records per topic; twelve per level). All 12 scene families have beginner/intermediate/advanced versions. Average English utterance length is about 8.8 whitespace-delimited words. One normalized English utterance repeats across records. Scene lengths vary (7, 8, 9, and 11 utterances); one scene contains adjacent utterances by the same speaker. Those are review flags, not automatic exclusions—turn segmentation can legitimately vary, but the repeated-same-speaker case should be checked in context. This automated screen is not a grammar, factuality, safety, or rights approval and does not claim the scripts are natural human transcripts.

## Decision

The user-approved slice is a bounded scripted-dialogue supplement, not enough data on its own. The full candidate manifest is now a 35-record partial seed; it is one-source/one-category, and its ignored prepared text files are absent from the current checkout. One approved row is omitted from the seed because its previously retained prepared text failed the manifest hash check. Reconstruct from the pinned approved-only JSONL, then verify every prepared-text hash. No training has started, and v2 is unchanged. Continue source review for a broader, rights-documented modern English base and separately obtain genuinely human-generated instruction/conversation data where its terms are clear.
