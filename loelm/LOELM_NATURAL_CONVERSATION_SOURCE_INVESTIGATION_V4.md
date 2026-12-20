# LoeLM Natural Conversation Source Investigation v4

**Disposition: strong commercial candidates have been identified, but no additional conversational payload could be acquired or admitted in this turn. No pilot training is authorized.** The investigation prioritized open, natural English exchange over task scripts and distinguished permission to train/distribute models from permission to redistribute data. Previously accepted quality reviews were not repeated; this turn focused on new provider terms, access routes, and the specifically requested SGD share-alike analysis.

## Executive findings

1. **Best natural-human candidate: Open Yap 1K.** Its full-corpus Data Use Agreement explicitly permits commercial training/fine-tuning, deployment, licensing and commercializing models/outputs, while explicitly forbidding raw-dataset redistribution, speaker re-identification and identifiable voice cloning. Its source describes unprompted calls between people who choose their conversation partner, explicit consent, compensation, human naturalness/expressivity review and transcript PII screening. The full release has 1,602 conversations / 1,000 hours / 239 speakers; its separate public sample is 16 conversations / 8.92 hours under CC BY 4.0. **Neither payload was acquired**: sample/full access is not available through this workspace's authorized GitHub-only data hosts; full access requires a provider request and acceptance of its DUA. The public sample and full corpus are different grants; do not infer sample terms from the full DUA or vice versa.
2. **Second promising candidate: otoSpeech 141h/280h.** Its provider and dataset card state CC BY 4.0 for both, participant consent, natural conversational phenomena, PII/sensitive-segment redactions and opt-in speaker profiles. The 141h release is selected using human reviews and processed; the 280h raw release retains varied acoustic conditions. Access is gated on Hugging Face and requires sharing account information; neither payload was acquired. It has no separate dataset research paper identified in the card (the card cites SSSD as inspiration). The content is topic-guided spontaneous conversation and includes session types such as random chat and product review; any future use should exclude product-review sessions if the metadata enables this. Confirm contributor release scope, recording privacy conditions, and model-weight obligations before admission.
3. **SGD remains a conditional, non-natural dialogue source.** Its pinned release expressly carries CC BY-SA 4.0 and commercial use is not prohibited by that license. Attribution is required; shared adaptations of the licensed dataset must carry the same or a compatible license. There is no explicit model-weights clause in the SGD license. Whether training, weights, or outputs are an adaptation and whether the SGD grant covers all crowdworker, simulator, database, and third-party content cannot be conclusively determined from the license/paper; qualified counsel must decide before commercial training or distribution.
4. **No source-family expansion this turn.** The only admitted dataset remains the previously staged SGD family: **11,646 train / 1,845 development / 2,934 evaluation conversations**, spanning 20 task domains, but all task-oriented and from one family. Open Yap and otoSpeech are strong leads, not acquired records. Do not count discovery claims as data.
5. **Contamination artifacts:** actual pretraining text and the previously referenced reviewer-prompt file remain absent from the workspace. I audited the distinct 20-item `loelm/real_prompt_benchmark.jsonl` as a limited visible benchmark, not as a substitute for the missing reviewer prompts. Exact prompt matches were 0/20 against staged SGD utterances and 0/20 against the retained QA prompts/responses. One visible benchmark string, “Hey,” occurs in the CCPE-only tokenizer-fit text; that is a common greeting, but it is a literal overlap and must not be concealed. No actual pretraining-text scan was possible.

## Existing admitted dialogue inventory (unchanged)

| Dataset family | Train | Development | Evaluation | Total conversations | Decision |
|---|---:|---:|---:|---:|---|
| SGD, screened/staged under v2 process | 11,646 | 1,845 | 2,934 | **16,425** | Conditional dialogue staging only; not pilot-authorized |
| Newly admitted v4 sources | 0 | 0 | 0 | **0** | None |

The SGD official train/dev/test records have zero exact full-conversation text-hash overlap, as validated in v3. These are conversation-level splits within a single source family—not a family-held-out evaluation. The accepted v2/v3 reports remain the source for SGD sample-level human review, screening exclusions, and split hashes. v4 did not re-review the same SGD examples.

## Source investigations

### Open Yap 1K — strongest candidate for natural conversation, payload not acquired

**Fit:** Official materials describe free, two-speaker English conversations where participants invite their own partner, commonly a friend/family member, with no assigned topic. That is well aligned with everyday discussion, natural follow-ups, interruptions, backchannels and turn-taking. The 1,000-hour full release is listed as 1,602 conversations from 239 speakers. The 8.92-hour public sample is hand-picked and only 16 conversations / 8 speakers, so it is not a representative estimate of the full corpus.

**Actual permission evidence:** The provider's public DUA defines “Model” to include weights/adapters and explicitly authorizes commercial training, fine-tuning, evaluation, model deployment, licensing and commercialization of the models and outputs. The DUA also says the provider claims no ownership of resulting models/outputs. It prohibits sharing/reselling the corpus or derived materials that reproduce/reconstruct audio, transcripts or speaker metadata; it also prohibits re-identification and identifiable voice cloning. It requires access control, encryption, confidentiality, incident reporting and legal compliance. This is clearer on model distribution than a generic dataset license, but binds the recipient only after the organization accepts the applicable DUA version.

**Contributor/privacy:** The dataset card and DUA state participants explicitly consented and were paid. The DUA nevertheless describes the corpus as **pseudonymized personal data, not anonymous**; speaker IDs are stable. It forbids linking identities, allows speakers to withdraw from future collection/distribution, but does not require deleting data already delivered or retraining models. The card says transcript PII/content screens exclude flagged conversations. The recipient must comply with applicable data-protection law and cannot use the material contrary to the participant consent. These are meaningful safeguards, not a substitute for reviewing the final accepted agreement, applicable privacy-law basis, security capacity, retention/withdrawal implications, and project-specific consent scope.

**Access and admission:** The public sample is at a Hugging Face dataset repository; the full corpus requires a recipient application, review and portal delivery under the DUA. Neither host is in the permitted outbound-host list for payload acquisition in this workspace. No form was submitted, no DUA accepted, and no data were acquired or screened here. **Admitted count: zero.**

**Assessment:** Best lead for a future commercial natural-conversation corpus if the responsible organization accepts the DUA and can meet its security/privacy restrictions. Ask for the full-corpus DUA delivery and version/hash, collection/provenance documentation, withdrawal workflow, data-protection role details, and transcript/audio quality information. Do not use the sample as though it were the full release or vice versa.

### otoSpeech full-duplex 141h / 280h — promising natural topic-guided speech, payload gated

**Fit and quality evidence:** The official card describes two-party English conversation in varied real-world conditions, preserving overlap, interruptions and laughter. The 280h dataset is raw audio with speaker-separated channels. The 141h dataset is partly derived from 280h, selected based on human review, noise-reduced/enhanced, and supplemented with later recordings; the provider warns the hour counts are not additive. The 280h metadata distinguishes `random-chat` and `product-review` session types, with topic/hint metadata for random-chat. Review actual session metadata before selecting examples; exclude product-review and any sensitive topic unsuitable for LoeLM. No text transcript is supplied in the card, so any transcript-based use requires ASR, human verification, and preserving audio/text alignment and redaction intervals. This introduces transcription error and possible transformation/licensing questions.

**License and contributor evidence:** The primary dataset card and provider English-datasets page state **CC BY 4.0** for the 141h and 280h datasets. The card requires appropriate attribution, forbids speaker identification/de-anonymization/external linking, and requires respecting muted redaction intervals without reconstructing content. The provider says its datasets are recorded with participant consent; the card says profile fields are opt-in, speaker names are handles/not legal names, and some personally or sensitive segments are muted on participant request or automatic detection. These releases are not licensed as non-commercial, and CC BY 4.0 allows commercial reuse subject to its attribution and other terms. However, explicit consent-form scope, contributor rights in transcripts/metadata, and the status of trained weights are not fully specified in public materials; request those terms from the provider before admission.

**Access and admission:** Hugging Face states the repositories are gated and require agreeing to share account information before file access. The listed raw 280h payload totals 48.8 GB; the processed 141h payload is listed as 19.4 GB. No payload was fetched and the access gate was not accepted. **Admitted count: zero.** Ask for permitted file transfer/approval, exact repository revision and hashes, consent/privacy documentation and an authorized text/transcript path. These dataset cards provide no standalone source-paper conditions for otoSpeech itself; SSSD (Sheikh et al., Interspeech 2025) is cited as methodological inspiration, not as the source or license for otoSpeech.

**Assessment:** Promising secondary source after access, privacy/legal confirmation and human sample review. 141h may be the better initial review target for acoustic quality, but the random-chat subset and topic distribution must be measured; product-review/session content could be too task- or product-centric.

### Prior sources and quarantines (no repeated payload review)

- **BYU Chit-Chat:** v3 acquired and hashed its payload but admitted zero because the paper reports participant permission for research purposes, whereas commercial training permission is unresolved. It remains quarantined. No new copy or text processing was performed.
- **MultiWOZ 2.2:** remains quarantined; the data-specific license mismatch is unresolved. No records admitted.
- **ReDial:** its first-party CC BY 4.0 / consent / ethics evidence is in v3, but its imposed movie-only collection makes it a poor addition to already movie-heavy CCPE. No new acquisition.
- **DailyDialog:** the previously documented CC BY-NC-SA 4.0 restriction excludes it absent commercial permission.
- **QuAC/OASST1:** payload access constraints from previous reviews persist; no repeat access attempts.

## SGD commercial-use and share-alike assessment

**Primary evidence:** the pinned SGD repository README calls the corpus an annotated multi-domain task-oriented dataset and says dialogues were generated with a dialogue simulator and paid crowdworkers. The same repository's `LICENSE.txt` is CC BY-SA 4.0; the README requests citation to Rastogi et al. The official license permits commercial activity, subject to attribution and ShareAlike. It grants only rights the licensor has authority to grant and does not warrant clearance of other rights. Attribution and change notices should be maintained with all internal copies and any shared dataset-derived material.

**Share-alike effects:** if an adapted version of the SGD dataset is shared, the license requires the same or a Creative-Commons-designated compatible license. A combined/modified dataset and annotations need counsel's analysis. CC BY-SA 4.0 does not explicitly mention machine-learning training or model weights. It is therefore not established here whether training copies, weights/adapters, or generated outputs qualify as adapted/licensed material or whether copyright/database rights remain in them. Nor does the repository license independently document crowdworker consent scope, the simulator's rights in the scenario/dialogue structure, or all rights in real-world business names/address/phone data present in some source dialogue. No categorical “weights are free of SA” or “weights must be SA” conclusion is supportable from the source code alone.

**Decision:** Continue to keep the SGD candidates isolated and QA separate. Before commercial training or distribution of model artifacts trained on SGD, obtain qualified legal review of (1) contributor and source-owner authority, (2) third-party content/data, (3) whether training or model outputs/weights are adaptations, and (4) license compatibility for any intended distribution. This is a diligence gate, not a claim that commercial training is necessarily prohibited.

## Contamination artifacts and checks

- **Available tokenizer-fit text:** `loelm/data/external_acquisition_v1/tokenizer/ccpe_fit.txt`, SHA-256 from the existing fit manifest `26b66d7846d1bb1e6515366ae003ecbba3d740344bc8c39363d0ad445774ade1`. This is the CCPE-only tokenizer fit, not pretraining text.
- **Available visible benchmark:** `loelm/real_prompt_benchmark.jsonl`, 20 entries, SHA-256 `09fb7c7770aee21fc2a6564d1219eb2b61b5e5df98bda8998b9582a00ec51ccb`. It is a small task benchmark, not verified to be the previously referenced sealed reviewer set. Exact normalized strings: **0/20** match any staged SGD utterance; **0/20** match retained QA prompts/responses; one prompt (`Hey`) appears literally in the tokenizer-fit text. This overlap is expected at a common-word level but is recorded transparently. The full benchmark was not used to filter or modify data.
- **Missing pretraining text:** `loelm/data/modern/pretrain_train.txt` and `loelm/data/candidate_training.txt` are absent; no full pretraining-text scan can run. A manifest/source-family check is not a substitute.
- **Missing reviewer artifact:** `loelm/reviewer_batches/candidate-evaluation-v1/prompts.jsonl` is absent. The available 20-entry benchmark above cannot be assumed to be the prior sealed reviewer-prompt artifact. Exact/near-duplicate audit against the actual reviewer prompt set remains blocked.
- No reviewer prompt was exposed to any builder, and no dataset was modified based on benchmark prompts. Request the actual source files through approved workspace access; retain their hashes and run a separate read-only exact/near-duplicate audit before any future readiness decision.

## Hash preservation and checkpoints

- SGD archive remains `19da4aa3159d113a073ae1bce75ae46c290323d73e512df7d58c8e616dc776b9`; staged train/dev/test hashes are recorded above. No SGD source archive or staged file was edited.
- The v1 acquisition audit was rerun in v4 and all five original CCPE/SQuAD/NQ-Open payload hashes matched their expected values. The exact values remain in `loelm/ALTERNATIVE_DATA_ACQUISITION_V1.md` and `loelm/data/external_acquisition_v1/structured/audit.json`; the QA files remain a separate category.
- Checkpoint `loelm/checkpoints/loelm-en-v2.pt` remains SHA-256 `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`. No checkpoint was opened or modified for this investigation. No training or pilot run occurred.

## Recommendation

**Do not start training.** A commercially usable natural-conversation source is identifiable on paper—Open Yap 1K has unusually clear model-training and model-distribution clauses, and otoSpeech offers CC BY 4.0 conversation releases with consent/redaction claims—but neither payload is available in this workspace and neither has been human-screened for LoeLM. The admitted foundation is still only one task-oriented family. Preserve the present staging, then request an authorized Open Yap or otoSpeech transfer, review the exact accepted terms and source hashes, conduct human privacy/turn-taking/coherence/response-relevance review, create source-family-held-out development/evaluation data, and complete pretraining/reviewer overlap checks. Return for a fresh readiness review before any training authorization.

## Primary sources

- SGD repository, data collection, license and citations: <https://github.com/google-research-datasets/dstc8-schema-guided-dialogue>
- CC BY-SA 4.0 legal code: <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en>
- Open Yap public sample / dataset card: <https://huggingface.co/datasets/TheAgenticDataCompany/open-yap-1k>
- Open Yap 1K Data Use Agreement (model definition, commercial training/deployment, privacy and restrictions): <https://theagenticdatacompany.com/open-yap-1k/license>
- Open Yap collection/consent/access overview: <https://huggingface.co/blog/TheAgenticDataCompany/open-yap-1k>
- otoSpeech 280h card (access gate, collection, privacy, license, redactions): <https://huggingface.co/datasets/otoearth/otoSpeech-full-duplex-280h>
- otoSpeech processed 141h card (human-reviewed selection, access, CC BY 4.0): <https://huggingface.co/datasets/otoearth/otoSpeech-full-duplex-processed-141h>
- oto provider English dataset overview and access routes: <https://www.oto.earth/datasets/english>
- BYU Chit-Chat paper (participant purpose terms; quarantine rationale): <https://www.scitepress.org/Papers/2020/89399/89399.pdf>
- ReDial first-party source retained from v3: <https://redialdata.github.io/website/datasheet.html>
