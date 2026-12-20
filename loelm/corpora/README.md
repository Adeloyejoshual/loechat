# LoeLM basic English corpus

## Current draft

- File: `basic_english_seed.txt`
- Language: English only
- Level: beginner / everyday English
- Material: original short lessons, examples, questions and answers, reading passages, and dialogues prepared for this project.
- Status: draft seed; not yet an approved training corpus.

## Coverage

The seed includes greetings, family, everyday actions, basic grammar, questions, shopping, food, directions, time, feelings, reading comprehension, natural dialogue, polite expressions, vocabulary, sentence correction, and short writing.

## Important training gate

Do not pass this file directly to `loelm.train` yet. The current training entry point requires a document-level manifest validated by `loelm.validate_english_manifest`. The active candidate manifest is currently empty and requires documented rights evidence, a named reviewer, a review date, and a verified content hash.

On 2026-12-19, Adeloye Joshua Damilare (also referred to as Joshua) self-attested authorship of `basic_english_seed.txt` and `basic_english_extension.txt` and granted project-specific permission for those exact files. Their separate declarations are recorded in `BASIC_ENGLISH_SEED_RIGHTS.md` and `BASIC_ENGLISH_EXTENSION_RIGHTS.md`; attribution to Adeloye Joshua Damilare is required. These are specific first-party permissions, not open licences or public-domain claims. The extension remains a draft pending substantive content review and is not in the active candidate manifest. `basic_english_proposed_lessons_review.txt` and `five_categories_review_draft.txt` are assistant-prepared materials with no verified authorship or training permission; they are excluded from the candidate corpus. Do not weaken or bypass the validator to force a run.

## Next steps

1. Review and edit the lessons for accuracy, naturalness, and Nigerian English usage where appropriate.
2. Add more original examples and balance the six corpus categories in `loelm/ENGLISH_CORPUS_SPEC.md`.
3. Keep the frozen evaluation data separate from all training material.
4. Complete the required source and rights record before training.
5. Warm-start a separate candidate checkpoint from the existing v2 checkpoint, then compare it against the unchanged baseline.
