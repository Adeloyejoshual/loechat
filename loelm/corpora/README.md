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

This seed is newly drafted for the LoeLM project, but its authorship, permitted-use declaration, and exact training provenance still need to be recorded and reviewed through the project's source-eligibility process. Do not weaken or bypass the validator to force a run.

## Next steps

1. Review and edit the lessons for accuracy, naturalness, and Nigerian English usage where appropriate.
2. Add more original examples and balance the six corpus categories in `loelm/ENGLISH_CORPUS_SPEC.md`.
3. Keep the frozen evaluation data separate from all training material.
4. Complete the required source and rights record before training.
5. Warm-start a separate candidate checkpoint from the existing v2 checkpoint, then compare it against the unchanged baseline.
