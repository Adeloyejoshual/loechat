# LoeLM Dataset Quality and Rights Review v2

**Status: candidate data only; no pilot-training recommendation.** This revision adds a reproducible, stratified human content review and expanded source/rights investigation. No training was started, no checkpoint was modified, and no quarantined source was admitted. The five acquired payloads and their original hashes are preserved unchanged; v1's acquisition and audit artifacts remain authoritative for machine counts and row provenance.

## Executive decision

The current mix is not suitable for pilot training: only **1,184 / 170,784 (0.69%)** training examples are dialogue, and those are all drawn from one narrow movie-preference corpus. The remaining **99.31%** are QA (SQuAD and NQ-Open), which must remain a separate category and cannot stand in for conversational competence. Human review found that sampled CCPE is multi-turn but repetitive, heavily templated, and constrained by movie elicitation; SQuAD and NQ-Open behave as factual QA rather than natural exchanges. QA responses are sometimes underspecified or temporally stale, and NQ prompts include personal-search-like wording. There is no dialogue development set or independent conversation-family evaluation.

Rights are **not cleared for a training pilot**. Publisher-level CC BY/CC BY-SA statements and row attribution are useful evidence, not proof of contributor authorization, third-party rights, privacy clearance, or the legal status of trained weights. SQuAD/NQ share-alike implications and CCPE participant permissions require qualified review. A promising additional lead is the public CC BY 4.0 Open Yap 1K sample; the much larger full corpus is separately delivered under a restrictive DUA and has not been requested or acquired. Candidate-source investigation is not dataset admission.

## Human sample review (performed)

This is a structured inspection of source-backed examples, not a paper/web-only assessment. A deterministic hash-ranked sample was drawn from generated train/development rows using `SHA256("review-v2-" + source_record_id)`; for CCPE, five distinct retained training conversations were selected and one middle assistant turn per conversation inspected. For SQuAD and NQ-Open, three training and three development rows per source were selected. Sample IDs, prompts, answers, and source context were read directly from the preserved structured candidate data and source-linked fields. Sampling is reproducible with the same files and selection rule. This small review is qualitative triage, not a statistically powered quality estimate and not a legal clearance.

| Source / n | What was checked | Findings and disposition |
|---|---|---|
| CCPE-M / 5 conversations, 5 assistant turns | Context continuity, turn naturalness, answer fit, conversational usefulness | Examples follow understandable preceding turns, but assistant prompts repeatedly ask about movie likes/dislikes, named films and reasons. Some turns are abrupt or mechanically phrased (for example, “Do you like the movie …?”); user transcripts contain repetition, disfluency and grammar errors. The selected turns are valid continuations, not broad everyday conversation, greetings, explanations or varied follow-up behavior. Retain only as narrow-domain dialogue candidates pending rights review; do not use as evidence of general dialogue readiness. |
| SQuAD 1.1 / 3 train + 3 dev | Question/context alignment, answer support and completeness | Sampled answers were exact source-context spans and supported by their passages. They are generally short extractive fragments, not conversational explanations. A query about Doctor Who DVD availability is answered by a dated list of countries; QA framing can reward stale facts. Keep in QA-only category; preserve source passages and attribution. |
| NQ-Open / 3 train + 3 dev | Query naturalness, answer support/usefulness, privacy-like content | Queries are terse search-engine strings across unrelated subjects (historical facts, entertainment, sports, legislation); answers are often one entity/date and lack dialogue context or citations in the response. Wording resembles real information-seeking searches. No direct identifier was observed in these six, but that is not a privacy audit; prior automated email/phone triage excluded two rows only. Keep QA-only; require privacy and provenance diligence. |

The sample was not selected to maximize adverse findings and does not establish corpus-wide error rates. Human review did not resolve consent, factual truth against current sources, representativeness, bias, audio/transcription provenance, or licensing. No examples were invented or added.

**Reviewed source record IDs:** CCPE `ccpe-m:conversation:CCPE-de945:utterance:14`, `ccpe-m:conversation:CCPE-b63d5:utterance:10`, `ccpe-m:conversation:CCPE-0c282:utterance:10`, `ccpe-m:conversation:CCPE-15a6d:utterance:14`, `ccpe-m:conversation:CCPE-4494d:utterance:16`; SQuAD `squad-v1.1:train:article:a55c2c6a5444d2ad:qa:57267609f1498d1400e8e062`, `squad-v1.1:train:article:00cc7d9b5e8b0123:qa:570a83e04103511400d597e8`, `squad-v1.1:train:article:4c3802354d4518cb:qa:573023d8b2c2fd140056893f`, `squad-v1.1:dev:article:9b339e0d80f16695:qa:5728274cff5b5019007d9e26`, `squad-v1.1:dev:article:1aa72ae6dbae0fd2:qa:57268ff9f1498d1400e8e3e7`, `squad-v1.1:dev:article:8bb9e19c6a353158:qa:5728e07e3acd2414000e00ea`; NQ-Open `nq-open:train:line:37235:sha:ec042b57f5cef078`, `nq-open:train:line:4894:sha:5128944435cbef56`, `nq-open:train:line:86097:sha:26f1c5f4a31ee566`, `nq-open:dev:line:2594:sha:e8ad69bfa5468128`, `nq-open:dev:line:698:sha:9d5aa4b0fa3af192`, `nq-open:dev:line:2313:sha:e711d6d99fc9d066`.

## Source-by-source rights and quality review

### CCPE-M

- **Dataset claim:** Google Research's repository identifies CCPE as CC BY 4.0; cite the dataset/paper and preserve the license, source link, version and change notice in downstream redistributions. CC BY 4.0 generally permits commercial reuse subject to its conditions. This is not independent confirmation that the licensor had authority over each contribution.
- **Contributor / third-party questions:** The paper describes paid crowdworkers in a Wizard-of-Oz setup, with requester speech transcribed by another worker; it reports removal of pleasantries and technical interruptions and discusses prompting, low engagement and transcription/audio limitations. Obtain evidence of participant consent, worker terms, rights assignment/licensing, transcription permissions, and permission for model training and commercial deployment. Clarify whether referenced movie names, quoted descriptions or other third-party material create separate rights concerns. The repository license alone does not answer these questions.
- **Quality:** 502 source dialogues, but only 116 conversations / 1,184 assistant-turn examples survived the builder's role-structure filter. Movie-preference concentration and templated elicitation make this a narrow slice, not an adequate everyday-dialogue base. Human sample supports the machine-identified domain limitation.
- **Decision:** Candidate-only; exclude from pilot until contributor-rights evidence and human/legal review are satisfactory. No blanket claim of consent or clearance.

### SQuAD 1.1

- **Dataset claim:** The official SQuAD website states the downloadable dataset is CC BY-SA 4.0. The separate MIT repository license applies to repository software, not automatically to the dataset. Provide SQuAD author/paper attribution, license link, and indication of modifications; retain Wikipedia article/page provenance for passages.
- **Share-alike / commercial:** CC BY-SA permits commercial reuse subject to attribution and share-alike when sharing adaptations. The corpus combines crowdworker-authored questions with Wikipedia-derived passages/answers. Determine whether each component is covered by the asserted license and whether a training corpus, model weights, outputs or other derivatives constitute adaptations or require a compatible license. These are unresolved legal questions; do not assume weights are or are not covered.
- **Contributor / third-party questions:** Confirm the organizers' authority to license crowdworker questions and to combine them with Wikipedia text under these terms. Verify any page-level exceptions or attribution requirements and the exact applicable Wikipedia license/version for source excerpts. Crowdworker compensation is not itself proof of rights transfer or consent to commercial model training.
- **Quality:** In the six sampled rows, answer spans matched their contexts; responses were predominantly short extractive answers. QA quality does not demonstrate natural dialogue quality. Historical/context-dependent facts may become stale.
- **Decision:** Keep in a separate QA category; no pilot use until share-alike and contributor/third-party questions are cleared.

### NQ-Open / Natural Questions subset

- **Dataset claim:** NQ-Open documentation identifies a CC BY-SA 3.0 release and requests citation to the underlying Natural Questions and NQ-Open work. Preserve both attributions, exact release/revision, source IDs and changes. Commercial reuse is allowed under the stated license subject to its conditions, but share-alike compatibility and downstream-model treatment remain unresolved.
- **Contributor / privacy / third-party questions:** The original Natural Questions work characterizes prompts as anonymized, aggregated Google Search queries, with answers derived from Wikipedia. Anonymization does not determine whether query text may contain sensitive personal information or whether its original collection terms permit this downstream use. Obtain source-owner confirmation about query rights, aggregation/privacy safeguards, and commercial model training. Review Wikipedia provenance and attribution at answer/context level where available. The two records filtered by heuristic are not evidence that remaining rows are clear.
- **Quality:** Sampled prompts look like terse search queries; answers can be one-word or date strings with little explanatory context. This is QA, not multi-turn dialogue. Check factual currency and answer grounding before use.
- **Decision:** Keep QA-only and candidate-unreviewed pending privacy, provenance and BY-SA review.

The applicable legal codes and source pages are referenced in v1 and the research log. This report is operational diligence, not legal advice.

## Preserved payloads and acquisition results

Payload files were successfully refreshed and every SHA-256 matched v1. No raw payload was overwritten with a different revision.

| Payload | SHA-256 |
|---|---|
| CCPE `ccpe/data.json` | `4ff051ea7ea60cf0f480c911c7e2cfed56434e2e2c9ea8965ac5e26365773f0a` |
| SQuAD `train-v1.1.json` | `3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955` |
| SQuAD `dev-v1.1.json` | `95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9` |
| NQ-Open `NQ-open.train.jsonl` | `0c93aaf13b12f855628489665e4ef85ffb8573ad444646f11f4fabdc57a0aabf` |
| NQ-Open `NQ-open.dev.jsonl` | `f15567f38099f3615f5b8a685c0aef449c11ad90d3da3735e8d1b98115b40616` |

The v1 structured candidate counts and audit remain unchanged: 170,784 train (1,184 dialogue; 169,600 QA) and 13,381 development (all QA). Dialogue is approximately **0.69%** by training example count. There is no retained dialogue development data. Machine audit found no exact prompt-answer duplicates or normalized train/dev prompt overlap, no SQuAD article overlap, no CCPE conversation overlap, and no exact NQ-Open question overlap; complete inputs are at most 576 tokens. These structural checks are not quality, privacy, rights, or semantic-contamination clearance.

## Additional conversational English sources investigated

| Lead | Relevance | Rights/access evidence and key limitations | Current disposition |
|---|---|---|---|
| **Open Yap 1K public sample** | Strong fit: real two-speaker, free-topic English conversations, no assigned topic/partner; may capture ordinary interaction and backchannels | Public sample is described as 8.9 hours / 16 conversations under CC BY 4.0, with a hand-picked (not random) sample. The full 1,000-hour release is separate, requires approval and a DUA; it contains pseudonymous personal voice data and contract restrictions including non-redistribution, no re-identification and no identifiable voice cloning. Full data is not acquired. Obtain exact sample revision, sample-level license/provenance and consent/third-party confirmations; human-review audio/transcript alignment, privacy and conversational quality. | Highest-priority lead for authorized sample review, but not yet admitted or acquired. Full corpus excluded from consideration without explicit DUA/privacy assessment. |
| **MultiWOZ 2.2** | English human-human multi-turn dialogue across travel/service domains; usable for dialogue structure and explanations/follow-ups | Dataset documentation claims Apache-2.0 and describes about 10,438 dialogues / 52,190 turns. The language is task-oriented Wizard-of-Oz, with booking, slot-state and system conventions; less everyday open conversation. Confirm the authoritative license applies to all underlying dialogue and contributor contributions; inspect for templating, synthetic/system-like turns and personally identifying details. | Secondary candidate to investigate; not acquired or admitted. |
| **QuAC** | Information-seeking conversational QA with follow-up questions; useful for coherent multi-turn exchanges | Official site reports CC BY-SA 4.0; acquisition was previously blocked because the hosted payload is on an unauthorized S3 domain. Share-alike, source passage attribution and contributor-rights diligence remain. | Revisit only with authorized payload transfer; QA/dialogue hybrid must be tagged separately from everyday chat. |
| **OASST1** | Multi-turn assistant conversations and follow-ups; potentially broader than CCPE | Payload on Hugging Face was inaccessible under current network allowlist; prior review noted Apache-2.0 labeling, but contributors' rights, provenance and record quality need review. | Alternative access path required; not admitted. |
| **Dolly-15k** | Instruction/response data, some conversational tone | Payload access was blocked; CC BY-SA claim and crowdworker rights need checking. Not a strong everyday multi-turn source by itself. | Not admitted; alternative access path required. |
| **DailyDialog** | Everyday greetings, daily-life topics and multi-turn exchanges | CC BY-NC-SA 4.0 claim conflicts with unrestricted commercial use; source contributor and downstream obligations also need review. | Excluded for intended commercial-use pathway absent separate permission. |
| **Chit-Chat / synthetic dialogue collections** | Potentially large conversational volume | Search results surfaced a purported MIT Chit-Chat dataset and newer synthetic dialogue releases, but discoverability alone did not establish authoritative ownership, prompt provenance, consent or reliable quality. Synthetic corpora risk formulaic exchanges and model-family contamination. | Do not acquire based only on aggregator claims; require primary owner documentation and human inspection first. |
| **ABCD / PragmatiCQA** | Support dialogues / community QA could provide useful multi-turn breadth | Existing privacy/provenance/rights blockers documented in v1 remain unresolved. | Stay quarantined; excluded. |

Search review also surfaced corpora with non-commercial restrictions, narrow movie recommendations, scripted transactions, or voice-only data with additional personal-data/DUA constraints. No new source was silently added to counts. The most compelling next action is an authorized inspection of the small Open Yap public sample, plus pursuit of a permitted QuAC/OASST1 transfer. Even these sources require their own provenance, privacy, rights and human-quality gates.

## Development independence and contamination

- The current development split is QA-only. Its source families are disjoint from the recorded tokenizer-fit family (CCPE) and absent from the approved pretraining-source manifest; SQuAD is article-disjoint and NQ-Open questions are exact-overlap-free. This supports source-family separation from the *recorded* pretraining/tokenizer inputs, not proof of complete independence.
- The local pretraining text was unavailable, so no direct text/near-duplicate scan against actual pretraining material has been completed. The isolated reviewer-prompt artifact was also unavailable; overlap against reviewer prompts is unverified. Do not treat manifest-family checks as substitutes.
- Do not use the current QA development set as a conversational evaluation. For genuine development data, reserve entire source families absent from all pretraining and tokenizer fitting, with conversation-level grouping, no training-derived prompts, and documented source revision/hashes. If using one source for training, hold out distinct conversation groups and document family overlap; a genuinely independent evaluation should come from a separate cleared source family.

## Blockers and required gates

1. **Rights:** obtain qualified review of CC BY-SA 3.0/4.0 scope, attribution/notice implementation, compatibility, and model/weight obligations; establish CCPE and SQuAD contributor authority/consent; establish NQ query provenance/privacy; verify all embedded third-party content.
2. **Dialogue volume/diversity:** acquire and human-review an authorized, rights-cleared everyday conversational source. Prioritize greetings, mundane exchanges, explanations, clarifications, follow-up questions and natural multi-turn transitions. Track conversational dialogue separately from task-oriented dialogue and QA. Do not let the movie-only CCPE source dominate.
3. **Human quality:** extend review to a predeclared stratified sample across train/dev, conversation/source families and risk flags; record rubric scores and dispositions. Check factuality, coherence, role correctness, privacy, harmful material, repetition, transcription integrity and context truncation. Preserve the present sample IDs/results.
4. **Independent evaluation:** create a rights-cleared development/evaluation set from an absent source family and absent pretraining/tokenizer exposure. Retrieve the reviewer prompt and actual pretraining text only through authorized workspace access; run read-only exact and near-duplicate overlap checks, never ingest reviewer prompts.
5. **Quarantine and process:** keep ABCD, PragmatiCQA, Taskmaster-derived materials, OpenStax and any uncertain-rights sources excluded until the recorded issues are resolved. Preserve hashes and source provenance. No artificial data generation to inflate counts.

## Recommendation

**Do not start pilot training.** Quality, dialogue proportions, rights clearance and independent dialogue evaluation are all insufficient. Continue source investigation and rights diligence; acquire/review only sources through authorized access, preserve originals and hashes, maintain QA as a distinct category, and produce a further readiness review before requesting any training authorization. Existing checkpoint SHA-256 remains `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`; it was not opened or modified in this review.

## Research references

- CCPE repository and paper: <https://github.com/google-research-datasets/ccpe> · <https://aclanthology.org/W19-5941/>
- SQuAD official page and dataset card: <https://rajpurkar.github.io/SQuAD-explorer/> · <https://huggingface.co/datasets/rajpurkar/squad>
- Natural Questions paper and NQ-Open card: <https://research.google/pubs/natural-questions-a-benchmark-for-question-answering-research/> · <https://huggingface.co/datasets/google-research-datasets/nq_open>
- Open Yap sample/repository, sample access and full-corpus DUA: <https://github.com/The-Agentic-Data-Co/open-yap-1k> · <https://huggingface.co/datasets/TheAgenticDataCompany/open-yap-1k> · <https://theagenticdatacompany.com/open-yap-1k/license>
- MultiWOZ 2.2 card/repository: <https://huggingface.co/datasets/pfb30/multi_woz_v22> · <https://github.com/budzianowski/multiwoz/tree/master/data/MultiWOZ_2.2>
- QuAC: <https://quac.ai/>; access constraints and non-commercial alternatives are summarized in v1.
- Creative Commons legal codes and compatibility guidance: <https://creativecommons.org/licenses/by/4.0/legalcode.en> · <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en> · <https://creativecommons.org/licenses/by-sa/3.0/deed.en> · <https://creativecommons.org/share-your-work/licensing-considerations/compatible-licenses/>
