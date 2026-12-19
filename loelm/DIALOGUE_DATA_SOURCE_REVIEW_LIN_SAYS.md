# Dialogue-data source review: Everyday English Conversations (Lin Says)

**Status: candidate supplemental source; all reviewed rows remain pending human rights approval. Not a training corpus.**

## What the source claims and what was checked

- Repository: <https://github.com/lin-says/everyday-english-conversations>
- Pinned repository revision: `1c4a8ddfc5ea28c7b96c9040d1192996e5b0371b`
- Dataset README describes 1,482 short, scenario-based English conversations, 11,849 lines, three proficiency levels and six topics. It says every conversation was written for the Lin Says product and calls them real-life scenes.
- The repository includes a full CC BY 4.0 license text and marks the collection “Free to use under CC BY 4.0.” This is stronger source-level documentation than the unresolved Dolly/OASST leads, but it remains the repository maintainer's assertion. A human reviewer must verify the licensor's authority, attribution obligations, any third-party material, applicable terms and intended training/checkpoint use.
- The data is scripted educational dialogue written for the platform, not verified transcripts of naturally occurring human conversations. It may be useful only as a capped conversational/phrase-learning supplement, not as a substitute for broad modern-English text or genuinely spontaneous dialogue.
- The pinned `data/scenes.jsonl` Git blob is `d8441a4e66519edde2f165cc470f2b24f625d796` (12,665,703 bytes; SHA-256 of the raw file: `4395e906ec28295db7f05abdeee2ee022828bdd344fc57da667dd90a25a44acc`). The record structure contains scene IDs, level/topic, per-line speaker and English text, translations, and canonical scene URLs. Metadata and selected record hashes were inspected; source text was not saved in the workspace or used for training.

## Small balanced review queue

`loelm/source_review_queues/lin_says_dialogue_pilot.csv` lists **36 specific conversation records**: two scene families per each of the source's six topics (`daily`, `food`, `social`, `travel`, `work`, `china`), across beginner/intermediate/advanced versions. Each row pins the repository revision and records a per-record SHA-256, scene URL, declared CC BY 4.0, and explicit pending-review status. This balances the *review sample* across the source's topics and levels; it does not establish a final corpus mix.

The queue is metadata-only. It deliberately has a non-approved status and is not the gated `data_sources_en_candidate.csv`. Do not treat it as ready for preparation or training. Before promoting any row, a human rights reviewer must inspect that exact scene, confirm rights and attribution/provenance (including translated fields or embedded third-party text), check privacy/suitability, and confirm the intended use. Exclude any row whose authority or terms are unclear.

A fail-closed exporter is available as `loelm.prepare_lin_says_dialogue`. It refuses to write anything unless every queued row has `rights_review_status=approved`, reviewer/date/notes, an exact reviewed licence, permitted-use declaration, attribution decision, and matching record/source-file SHA-256. After a human has completed all 36 reviews and the pinned JSONL file is available locally, run:

```sh
python -m loelm.prepare_lin_says_dialogue \
  --source-jsonl /path/to/pinned/data/scenes.jsonl \
  --review-queue loelm/source_review_queues/lin_says_dialogue_pilot.csv \
  --output-dir loelm/data/raw/en/lin_says \
  --manifest loelm/data_sources_en_candidate.lin_says.csv
```

The result is only a supplemental dialogue slice, not a complete corpus and not a reason to dispatch training by itself. Preserve attribution and do not use the generated files until the wider corpus and frozen-test review gates are also satisfied.

### Automated record-integrity and format screen

Against the pinned source blob and the exact 36 queued IDs, the source-file and per-record hashes matched; all 36 IDs were present and English fields/speakers were nonempty. The sample contains 291 English utterance lines across 36 records (six records per topic; twelve per level). All 12 scene families have beginner/intermediate/advanced versions. Average English utterance length is about 8.8 whitespace-delimited words. One normalized English utterance repeats across records. Scene lengths vary (7, 8, 9, and 11 utterances); one scene contains adjacent utterances by the same speaker. Those are review flags, not automatic exclusions—turn segmentation can legitimately vary, but the repeated-same-speaker case should be checked in context. This automated screen is not a grammar, factuality, safety, or rights approval and does not claim the scripts are natural human transcripts.

## Decision

This is currently the most actionable greeting/everyday-dialogue lead identified, but it is not yet rights-cleared and is not enough data on its own. No training was started, the candidate manifest remains absent, and v2 is unchanged. Continue source review for a broader, rights-documented modern English base and separately obtain genuinely human-generated instruction/conversation data where its terms are clear.
