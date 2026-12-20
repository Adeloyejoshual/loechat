# LoeLM Conversational Data Acquisition v2

**Outcome: one additional dialogue source acquired, privacy/topic-screened and admitted to dialogue-only staging; training remains prohibited.** This effort did not reuse the QA datasets as dialogue, invent examples, modify checkpoints, or alter prior acquired files. The new corpus materially increases multi-turn English dialogue volume, but remains heavily task-oriented and not sufficient by itself for broad natural conversation.

## Admitted dialogue counts

| Source / upstream split | Acquired upstream | Screened and admitted to v2 staging | Turns admitted | Use category |
|---|---:|---:|---:|---|
| Google Schema-Guided Dialogue (SGD), train | 16,142 conversations | **11,646** | 223,482 | Dialogue training candidate |
| SGD, dev | 2,482 | **1,845** | 33,542 | Dialogue development candidate |
| SGD, test | 4,201 | **2,934** | 54,416 | Dialogue evaluation candidate; preserve as sealed holdout |
| **Total** | **22,825** | **16,425** | **311,440** | **Dialogue only** |

Counts include whole conversations meeting the stated screening rules, not utterance-level fragments. They are staged for the dialogue category; this is **not training authorization**. The current dataset is multi-turn, alternating user/system interactions. Training source examples were not mixed with SQuAD or NQ-Open QA.

The retained data cover **20 service/domain categories** in the staged splits: Events, Flights, Hotels, Buses, RentalCars, Restaurants, Movies, Music, Travel, Media, RideSharing, Weather, Banks, Calendar, Homes, Services, Trains, Alarm, Messaging and Payment. This is domain diversity within one dataset family, not 20 independent sources. The entire corpus is synthetic-scenario / task-oriented Wizard-of-Oz dialogue, not spontaneous everyday conversation.

### Screening and privacy handling

The pinned release was screened conversation-by-conversation. Entire conversations were excluded if any user/system utterance matched a conservative email/telephone-like pattern or a healthcare/sensitive-topic lexicon (medical/health, clinic, doctor, dentist, mental-health and related terms). The build excluded 4,496 train, 637 dev and 1,267 test records in total: 4,496/637/1,266 were excluded by the contact/sensitive-topic filters, and one additional test record was excluded for invalid turn structure. No email/phone-like or sensitive-keyword matches remained in admitted utterances on a separate post-build scan. The structured dialogue output contains only the source utterance text and role; underlying service-result/database payloads and metadata were not copied into staged JSONL.

These are heuristic screens, not a guarantee of anonymity or absence of personal data. Phone-shaped content can be a false positive, and unrecognized names, locations or sensitive details can evade a regex/keyword filter. Human review found some business names and street addresses in task dialogue; they appear to be business details rather than personal contact records, but third-party data provenance remains a review concern. Further privacy review is required before training or release.

### Human quality review

A deterministic hash-ranked sample of three retained conversations from each split was manually inspected (`SHA256("sgd-human-review-v2-" + dialogue_id)`), with role sequence, context, naturalness, response relevance and privacy/sensitivity checked. Reviewed IDs:

- Train: `75_00002`, `94_00119`, `5_00093`
- Development: `5_00093`, `13_00039`, `17_00042`
- Test: `13_00039`, `9_00065`, `1_00122`

Findings: conversations generally sustain context across multiple turns and contain realistic clarification/follow-up patterns (e.g. changing a flight, requesting alternatives, adding hotel or weather needs). They are useful for turn-taking and task continuity. Quality is uneven: awkward and ungrammatical phrasing, formulaic confirmations, abrupt system responses and simulator-like slot elicitation occur. The sample includes entertainment/media tasks and customer-service style exchanges, not open-ended social chat, educational tutoring, everyday greetings or sustained explanations. A few polite closings appear but greetings are uncommon. As a result, these data can add conversational structure but should not be represented as broad natural English interaction.

This nine-conversation sample is qualitative triage only, not a corpus-wide error estimate. It does not independently verify all factual details, worker consent, privacy, fairness, or every record. Human review of source examples did not re-review CCPE/SQuAD/NQ; those findings remain in the accepted v2 rights review.

## Licensing, attribution and provenance

### SGD (admitted with conditions)

- **Pinned source:** `google-research-datasets/dstc8-schema-guided-dialogue` commit `e852981ae34990f4358979625854259302feaa78` (archived upstream repository).
- **Evidence:** the pinned upstream `README.md` expressly states SGD and SGD-X are released under **Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)** and requests citation to the SGD paper. The pinned `LICENSE.txt` contains the CC BY-SA 4.0 legal code. The README describes dialogues generated with a dialogue simulator and paid crowdworkers; it describes SGD-X schema variants as written by paid crowdworkers. Only the base SGD train/dev/test split was transformed for staging; SGD-X variants were not admitted.
- **Commercial use:** CC BY-SA 4.0 allows commercial reuse, subject to attribution and share-alike conditions. It is not a non-commercial dataset. Attribution is embedded on every staged row and in the manifest. Cite Rastogi, Zang, Sunkara, Gupta, Khaitan et al., “Towards Scalable Multi-domain Conversational Agents: The Schema-Guided Dialogue Dataset,” AAAI 2020, and link the license/source. Changes (privacy/topic exclusions and role/text-only transformation) must be stated if sharing an adapted dataset.
- **Outstanding rights questions:** the publisher’s license and report of paid crowdworkers do not independently prove each contributor's authorization for all downstream commercial model training, establish coverage of underlying simulator/database content or third-party names/addresses, or settle whether trained weights/outputs are an adaptation under share-alike. Keep staged data internal, preserve attribution and source IDs, and obtain legal review of downstream obligations before training or distribution. Do not redistribute raw or staged data until that review approves the applicable terms.
- **Decision:** admitted to controlled dialogue staging because the primary source expressly applies CC BY-SA 4.0 and permits commercial use under conditions. Not cleared for model training, checkpoint release or redistribution until the open legal/privacy gates are resolved.

### Additional source acquired but quarantined: MultiWOZ 2.2

- Pinned payload acquired from `budzianowski/multiwoz` commit `fe0c8e65cfcd8462bd33c86e35f21addc84ca82b`; archive SHA-256 `98e6b818f35b5eef50352e77e5f43a98c721510857e53be1da53b1fddc0833f8`.
- The repository root `LICENSE` is MIT for software, while some dataset cards claim Apache-2.0 for MultiWOZ 2.2. The pinned MultiWOZ 2.2 data README does not itself state a data license. This creates an unresolved mismatch in data-specific licensing evidence. It is task-oriented and contains contact details in utterances. **No MultiWOZ conversations are admitted or included in the counts above**; keep the acquired archive quarantined pending authoritative data rights evidence and privacy screening.

## Acquisition hashes and reproducibility

- SGD archive: `loelm/data/conversational_acquisition_v2/raw/sgd-e852981ae34990f4358979625854259302feaa78.zip` — SHA-256 `19da4aa3159d113a073ae1bce75ae46c290323d73e512df7d58c8e616dc776b9`.
- MultiWOZ archive (quarantined): `loelm/data/conversational_acquisition_v2/raw/multiwoz-fe0c8e65cfcd8462bd33c86e35f21addc84ca82b.zip` — SHA-256 `98e6b818f35b5eef50352e77e5f43a98c721510857e53be1da53b1fddc0833f8`.
- Staged output, row counts and split hashes: `loelm/data/conversational_acquisition_v2/staged/manifest.json`; data are `train.jsonl`, `dev.jsonl`, and `test.jsonl` in the same directory. The raw archive and generated payloads are ignored by Git, preserving original acquisitions outside tracked source files.
- Rebuild the screen from the pinned archive with `PYTHONPATH=loelm .venv/bin/python loelm/build_conversational_acquisition_v2.py`.
- Source record identity uses split + source-file path + dialogue ID. Upstream dialogue IDs are reused across official splits; exact normalized full-conversation hashes were checked and no identical conversations overlap between train/dev/test. Use official split and source file as part of provenance; do not treat bare dialogue ID as globally unique.

## Development and evaluation independence

The SGD dev and test files are separately held-out conversations from its official split; exact full-conversation text-hash overlap with train and with each other is zero after screening. The source family is absent from the recorded CCPE-only tokenizer fit and the approved pretraining-source manifest available in the earlier audit. Thus the split is independent at source-record level from this dialogue training candidate and has no *known* recorded source-family exposure to tokenizer fitting/pretraining.

However, actual pretraining text and the reviewer-prompt artifact remain inaccessible, so no direct exact/near-duplicate scan against those materials has been completed. Train/dev/test also share the SGD source family, so this is not a source-family-held-out test of transfer to unseen conversational sources. Keep the evaluation set sealed, verify pretraining text and reviewer-prompt overlap when those artifacts become available, and acquire a second independently cleared conversation family before claiming fully independent evaluation.

## Other conversational sources investigated

| Source | Acquisition decision |
|---|---|
| **Open Yap 1K public sample** | Strong natural-conversation lead: public sample described as 8.9 hours / 16 conversations under CC BY 4.0; actual sample payload is hosted on Hugging Face, outside the authorized network hosts for this workspace. Not acquired or counted. Full 1,000-hour release is separate and governed by a DUA with personal voice data and no-redistribution/re-identification/voice-cloning restrictions; not requested or acquired. |
| **QuAC** | Natural information-seeking multi-turn dialogue, but payload access remains blocked on an unauthorized S3 host. CC BY-SA 4.0 means commercial use is not categorically barred, but share-alike and passage rights still require diligence. Not acquired or counted. |
| **OASST1** | Potential broader multi-turn assistant exchanges; actual payload on Hugging Face unavailable under network restrictions. Prior source-license/contributor review remains as in v1; not re-investigated here. Not acquired or counted. |
| **DailyDialog** | Everyday interaction would fit conversational goals, but CC BY-NC-SA 4.0 is non-commercial. Excluded absent an appropriate commercial permission. |
| **MultiWOZ 2.2** | Actual repository archive acquired; license conflict and contact-pattern concerns left it quarantined with **zero admitted dialogues**. |
| **ABCD, PragmatiCQA, Taskmaster-derived, OpenStax and other uncertain-rights sources** | Remain excluded/quarantined under prior decisions; no repeat review or admission in this task. |

Dataset discovery is not counted as acquisition. Only the screened SGD records above are included as admitted dialogue staging data.

## Preserved prior corpora and separation

The five original CCPE/SQuAD/NQ-Open payload hashes in `DATASET_QUALITY_RIGHTS_REVIEW_V2.md` remain unchanged. No files in those raw payloads were overwritten, and no QA records were copied into v2 dialogue staging. Preserve QA as its own category. No existing checkpoint was opened or changed; no training was run.

## Remaining blockers and next actions

1. Resolve CC BY-SA 4.0 implications for model weights/outputs and verify contributor/simulator/database/third-party authority for commercial training; preserve dataset/paper attribution and change notices.
2. Obtain qualified privacy review of the screened corpus and manually inspect samples selected by risk/domain, since simple regex and topic filters are incomplete.
3. Improve domain balance toward genuine everyday conversations, greetings, open-ended explanations, educational dialogue and natural follow-ups. Current admitted source is all task-oriented and formulaic; do not let it masquerade as general chat.
4. Secure authorized access to a genuinely natural, rights-cleared conversational sample such as the public Open Yap sample, plus another independently licensed source family. Screen and count only after payload receipt and review.
5. Check actual pretraining text and sealed reviewer prompts for overlap when available. Preserve test holdout; do not use it for training or tokenizer fitting.
6. Keep MultiWOZ quarantined until data-specific licensing is made authoritative and contact data are removed/excluded.

**No training started. No protected checkpoint modified.** This acquisition adds a substantial, separately categorized dialogue candidate set, but it does not yet satisfy the broader goal of diverse, natural English interaction or authorize training.

## Primary evidence

- SGD pinned source repository: <https://github.com/google-research-datasets/dstc8-schema-guided-dialogue>
- SGD paper: <https://arxiv.org/abs/1909.05855>
- CC BY-SA 4.0 legal code: <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en>
- MultiWOZ pinned repository: <https://github.com/budzianowski/multiwoz/tree/fe0c8e65cfcd8462bd33c86e35f21addc84ca82b/data/MultiWOZ_2.2>
- MultiWOZ 2.2 card claiming Apache-2.0 (secondary evidence; conflict unresolved): <https://huggingface.co/datasets/pfb30/multi_woz_v22>
