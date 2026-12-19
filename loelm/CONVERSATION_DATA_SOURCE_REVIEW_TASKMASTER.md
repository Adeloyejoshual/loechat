# Conversation-data lead: Google Taskmaster datasets (TM-1, TM-2, TM-3)

**Status: promising source lead; not acquired, queued at record level, or approved for training.**

## Repository evidence inspected

- Repository: <https://github.com/google-research-datasets/Taskmaster>
- Pinned revision: `d92cb6af3005f1dc09c39e75e7daf4a04905e00b`.
- Inspected the repository README and the TM-1-2019, TM-2-2020, and TM-3-2020 documentation at that revision. Those dataset-specific README files each explicitly state that the named work is made available under CC BY 4.0. GitHub's repository-level license metadata is absent; rely on the dataset-specific notices as evidence to verify further, not a repository badge.
- TM-1 documentation reports 13,215 task-based dialogues, including spoken Wizard-of-Oz conversations and written self-dialogues, across six service domains. It describes USER speech as transcribed and assistant turns as written by trained operators or crowdsourced workers depending on dialogue type.
- TM-2 documentation reports 17,289 spoken two-person dialogues across seven domains; the README says users were crowdsourced and assistants were trained operators, with assistant turns played using text-to-speech.
- TM-3 documentation reports 23,789 movie-ticketing self-dialogues written by one crowdsourced worker for both roles. Its README describes clarification and repair examples but also highly scripted/task-constrained content.
- These are narrower task-oriented interactions, not general chat or technical support. TM-1/2/3 could merit a bounded conversational review because of their documented authorship and explicit dataset-specific attribution notices. No annotation files were fetched or sampled.
- TM-4-2024 was not assessed and is out of scope for this note.

## File-level screening queue (metadata only)

`source_review_queues/taskmaster_tm2_file_review.csv` lists the seven TM-2 domain JSON files at the pinned revision, with Git tree blob SHA-1 identifiers and byte sizes. These are metadata identifiers, not content SHA-256 hashes. The queue has blank human-review fields; every row is pending and marked not acquired. Review the exact dataset documentation, rights/provenance questions, and domain fit before authorizing any data download. This queue does not approve the JSON files or any conversation records for training.

## Required before inclusion

Only after source/file-level human review, acquire a deliberately small subset for inspection. Then establish record-level IDs and content SHA-256, verify contributor provenance and user-vs-assistant authorship, review privacy/sensitive or third-party material and online-sourced details, and create pending record-level rights/suitability decisions. Do not promote a conversation to the candidate corpus until its document-level fields are complete and human-approved. Apply the existing validator to prepared records; keep supplied evaluation/test splits out of training. Preserve the citation requested in each README and any CC BY 4.0 attribution obligations. No blanket approval follows from this discovery or the file-level queue.

## Fit

Taskmaster looks more directly relevant to natural assistant/user turn-taking, service requests, clarifications, and repair than the navigation or literary leads. It does not cover greetings broadly, coding help, or general factual/instructional English, so any future use should be small and category-capped, after review. Preserve `loelm-en-v2.pt`; no training was started.
