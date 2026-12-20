# LoeLM Conversational Dataset Validation v3

**Decision: NOT PILOT-READY. Do not train yet.** This consolidation checks the accepted v2 acquisition, investigates independent source families, preserves the existing evidence and hashes, and records unresolved commercial-rights and contamination gates. No training was run, no checkpoint was modified, and no QA data were reclassified as dialogue.

## Consolidated admitted dialogue inventory

| Family | Train | Development | Evaluation | Turns | Status / characterization |
|---|---:|---:|---:|---:|---|
| Schema-Guided Dialogue (SGD), official train/dev/test after v2 filters | **11,646** | **1,845** | **2,934** | **311,440** | Only admitted v2 dialogue family; multi-turn, 20 service domains, simulated/task-oriented. Commercial use under CC BY-SA 4.0 conditions; not yet training-authorized. |
| **Total admitted dialogue staging** | **11,646** | **1,845** | **2,934** | **311,440** | **One independent dataset family; 16,425 conversations total.** |

Counts refer to actual acquired, screened, and staged conversation records. No discovery-only source is counted. Staged JSONL and audit details are in `loelm/data/conversational_acquisition_v2/staged/manifest.json` and its `train.jsonl`, `dev.jsonl`, and `test.jsonl`. The v2 human review and screening methodology are documented in `loelm/LOELM_CONVERSATIONAL_DATA_ACQUISITION_V2.md`; this report does not repeat that sample review.

### SGD source split and provenance validation

- Preserved pinned SGD source archive: commit `e852981ae34990f4358979625854259302feaa78`; SHA-256 `19da4aa3159d113a073ae1bce75ae46c290323d73e512df7d58c8e616dc776b9`.
- Staged output SHA-256: train `01e9d96b1678484a332ebe2348b7fffcd3d21e16fdeaa8041e8d511aae9503fd`; development `5f1dfe7fc2cf900bc1756680c9cf84a768a05c51ff157ca6ac98e7eb4d90c49f`; evaluation `d2211db4ef38e57f55427d1e901236b336c7f85f7cf522a9d8b89266154aa058`.
- Official split counts remain distinct by source record. The full normalized turn sequences were rehashed; exact full-dialogue overlap was **zero** for train–dev, train–test and dev–test. A source identity is `(split, source_file, dialogue_id)`: upstream bare dialogue IDs are reused across splits, so bare IDs must not be treated as globally unique.
- This is record-level separation within the **same SGD family**, not a source-family-held-out evaluation. It does not establish independence from unknown pretraining content.

### Quality findings carried forward from documented human review

The accepted v2 review inspected nine deterministic, source-linked conversations across SGD train/dev/test and reported sustained task context and useful clarification/follow-up behavior, but also template-like confirmations, awkward grammar, simulator-like slot elicitation, and narrow task domains. The dataset has some genuine multi-turn structure but is not spontaneous open-domain chat. Everyday greetings, casual discussion, natural explanations, and educational dialogue remain underrepresented. The review is qualitative and small; it is not a corpus-wide rate estimate. See v2 for rubric, record IDs and detailed findings.

## Additional independent families investigated

### BYU Chit-Chat Challenge dataset — payload acquired; zero admitted

- **Actual payload:** GitHub archive at `BYU-PCCL/chitchat-dataset@ff8b113e06146003fc22c91202a03786297d1709`. Archive SHA-256 `11de52dd74c8db9a3a4ff8d0a12e285589b05f767b1722579aeabacc26e6ab94`; embedded `chitchat_dataset/dataset.json` SHA-256 `d2a5d0bf6acf354fef51f3af39cbece2220d3b8f6086b658c3d335105798312a`.
- The acquired JSON contains **7,168 conversations, 258,145 utterances/message entries and 1,315 pseudonymous participant IDs**. These are raw payload counts only: **0 screened/admitted records** are included in the LoeLM staging totals.
- **Relevance:** The project paper describes an online competition that randomly paired university students to chat on pre-defined topics. It describes friendly conversation and explicit conversational exchange—more aligned with natural casual interaction than SGD—while also reporting contest/scoreboard talk as a recurring artifact and some noise.
- **Rights conflict / disposition:** The GitHub repository carries an MIT license, but that alone does not establish rights in each participant's contribution. The authors' contemporaneous account states that participants agreed to use and share their conversations **for research purposes**; this does not clear commercial LoeLM use and is inconsistent with treating the code/package MIT label as sufficient dataset-wide commercial permission. The actual release provides stable pseudonymous sender UUIDs and timestamps, creating linkage/privacy risk; contributor terms, privacy notice, withdrawal/retention rules, and commercial reuse permission are not established by the dataset README. Accordingly, the payload remains in `loelm/data/conversational_acquisition_v3/quarantine/chitchat/`; it was not screened into or used for train/dev/eval, and no content sample was reproduced in this report. Request explicit rights-holder clarification/permission and privacy conditions before further processing or admission.
- The 2020 paper describes a previous corpus snapshot with different counts than the acquired 2020 GitHub release. Treat that as a provenance/version discrepancy requiring explanation, not as a reason to replace the acquired payload counts.

### ReDial — investigated, not acquired; deliberately not counted

- The first-party ReDial datasheet states CC BY 4.0, describes the Amazon Mechanical Turk collection, consent forms before tasks and ethics approval, and records an attempt to filter offensive/unfinished dialogue. CC BY 4.0 permits commercial reuse subject to attribution and other license conditions; participant terms and third-party movie-name/title rights still merit review.
- The corpus is explicitly constrained to movie recommendations, asks for multiple movie mentions and formal language. Since LoeLM already has movie-preference dialogue in CCPE and v3's priority is broader everyday interaction, ReDial would reinforce an overrepresented narrow domain rather than diversify it. It was not acquired or admitted.

### Open Yap 1K public sample — access blocker carried forward, no repeated investigation

The accepted v2 review identified the 8.9-hour / 16-conversation public sample as a strong natural two-speaker English lead with a stated CC BY 4.0 license and described participant-consent context; its actual payload is hosted on Hugging Face, outside the authorized network hosts available here. It is **not acquired or counted**. The 1,000-hour DUA corpus remains separate and is not being treated as an open sample. No repeated rights review was performed in v3.

### Other leads and exclusions

- **DailyDialog:** everyday conversational fit, but CC BY-NC-SA 4.0 is non-commercial; excluded absent a separate commercial grant. Prior evidence is retained in v1/v2; not re-reviewed or acquired.
- **QuAC / OASST1:** previously investigated, but authorized payload access is still unavailable in this environment. No repeat payload attempts or repeated rights analysis.
- **MultiWOZ 2.2:** remains quarantined. Its data-specific license mismatch and prior contact-pattern concerns remain unresolved. **Zero records admitted.** No re-review, re-build or reclassification in v3.
- **Taskmaster-derived, ABCD, PragmatiCQA, OpenStax and other uncertain-rights datasets:** remain excluded under previous decisions. No QA corpus was incorporated into dialogue counts.

## Licensing, contributor rights and commercial-use status

| Family | Public license evidence | Contributor/privacy finding | Commercial disposition |
|---|---|---|---|
| SGD | Pinned upstream README and LICENSE expressly identify CC BY-SA 4.0; attribution/citation and share-alike apply. | Upstream describes simulator-generated scenarios and paid crowdworkers. That statement and the license do not by themselves establish every contributor's scope of permission, third-party content rights, privacy clearance or model-artifact obligations. V2 screening removed contact-pattern and health-topic dialogues; heuristics are not complete. | Commercial use is permitted by the stated license only under its terms. Keep internal and not training-authorized until legal review resolves contributor scope, share-alike treatment of training artifacts, and privacy/third-party details. |
| BYU Chit-Chat | Repository code/package is labeled MIT; no separate dataset-specific grant resolving participant restrictions was found. | Paper reports participant agreement to research-use/share; payload has persistent UUIDs/timestamps and real human conversation. | **Not commercially cleared; quarantined, 0 admitted.** Seek explicit rights-holder permission and privacy terms. |
| ReDial | First-party site says CC BY 4.0 and documents participant consent and ethics approval. | Crowdworker-consented, domain-limited dialogues; residual offensive content and third-party movie-related content need review. | Commercially compatible at license level, with attribution, but not acquired because it is redundant movie-domain data and would not improve source/domain diversity enough. |
| Open Yap public sample | V2 documented sample-level CC BY 4.0 claim. | Consent and voice privacy must be assessed against actual sample and source terms; no payload here. | Not assessed beyond v2 evidence; inaccessible payload, not counted. |
| MultiWOZ 2.2 | Root software license conflicts with secondary dataset-card claims; data-specific terms remain unresolved. | Contact-like utterances and third-party entity details; not newly screened. | **Quarantined; 0 admitted.** |

No source was treated as cleared solely because code is permissively licensed. SGD remains a conditional staged source, not a legal opinion or final model-training clearance.

## Original QA assets and hashes (unchanged; separate category)

The existing acquired QA corpus remains excluded from dialogue totals and preserved separately. The v1 audit was rerun in v3 and all five payload hashes matched:

- CCPE `ccpe/data.json`: `4ff051ea7ea60cf0f480c911c7e2cfed56434e2e2c9ea8965ac5e26365773f0a`
- SQuAD `train-v1.1.json`: `3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955`
- SQuAD `dev-v1.1.json`: `95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9`
- NQ-Open `NQ-open.train.jsonl`: `0c93aaf13b12f855628489665e4ef85ffb8573ad444646f11f4fabdc57a0aabf`
- NQ-Open `NQ-open.dev.jsonl`: `f15567f38099f3615f5b8a685c0aef449c11ad90d3da3735e8d1b98115b40616`

No source data were modified in the audit, and no QA examples were mixed into the v3 conversational staging.

## Pretraining / reviewer-prompt contamination checks

A v3 workspace search found no actual pretraining-text files or reviewer-prompt artifact. The existing audit was rerun: it confirms the tokenizer fit used CCPE only and SGD is absent from the recorded pretraining-source manifest, but **actual pretraining text was unavailable**, so content-level exact/near-duplicate exposure could not be checked. Reviewer-prompt overlap remains unverified because the prompt artifact is unavailable. These are explicit blockers, not successful contamination checks. When authorized artifacts become available, run read-only overlap checks; never expose reviewer prompts to the builder or trainer.

The Chit-Chat payload also has no independent train/dev/evaluation split prepared. It remains fully quarantined and excluded, so no split from it is claimed. If commercial rights are resolved, assign partitions before use and prevent participant-ID overlap across partitions (conversation-level random splitting alone may leak recurring participants); then check contamination against tokenizer/pretraining materials and reviewer prompts.

## Pilot-readiness recommendation

**Not ready for pilot.** The staged total of 16,425 conversations is entirely one licensed-but-conditional family of simulated task-oriented dialogues. The best-investigated natural everyday source, BYU Chit-Chat, cannot currently be used commercially under the participant-use evidence; ReDial would mostly repeat movie preference; Open Yap's sample payload is inaccessible. Thus the present foundation is not sufficiently diverse in source families or interaction style to meet the user's goal. Rights interpretation for SGD model artifacts, direct pretraining/reviewer overlap, privacy validation, and a second commercially cleared natural-conversation source remain unresolved.

Recommended next steps (no training):
1. Ask BYU rights holders whether the Chit-Chat participant agreement was amended or whether explicit commercial model-training permission can be granted. Do not use its raw human conversations unless permission, privacy conditions and deletion/withdrawal terms are resolved.
2. Seek an authorized transfer of the small Open Yap public sample and preserve exact revision/hash; perform consent/privacy and human sample review before admission.
3. Obtain qualified counsel's assessment of SGD CC BY-SA 4.0 coverage for model training, weights and outputs; retain the official attribution and modification provenance.
4. Secure a second non-commercially-restricted, rights-cleared natural everyday English dialogue family, ideally greetings, casual exchange, explanations and follow-ups. Do not duplicate movie preference or add generic synthetic records to inflate counts.
5. Obtain the actual pretraining text and sealed reviewer prompts through approved access; run documented exact and near-duplicate scans before readiness reconsideration.
6. Keep the SGD test split sealed, maintain QA as separate, and keep MultiWOZ quarantined.

No pilot run should begin without separate explicit authorization. Existing protected checkpoint contents were not opened or changed.

## Source references

- SGD source, license, data README: <https://github.com/google-research-datasets/dstc8-schema-guided-dialogue>
- SGD paper: <https://arxiv.org/abs/1909.05855>
- BYU Chit-Chat repository and MIT license: <https://github.com/BYU-PCCL/chitchat-dataset>
- Myers, Etchart & Fulda, *Conversational Scaffolding*, DOI `10.5220/0008939900690078` (describes student competition, participant use/share for research, and dataset characteristics): <https://www.scitepress.org/Papers/2020/89399/89399.pdf>
- ReDial first-party license and dataset card: <https://redialdata.github.io/website/> · <https://redialdata.github.io/website/datasheet.html>
- CC BY-SA 4.0 legal code: <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en>
- CC BY 4.0 legal code: <https://creativecommons.org/licenses/by/4.0/legalcode.en>
