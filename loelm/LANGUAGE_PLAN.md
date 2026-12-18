# LoeLM Global Multilingual Data Plan

## Goal

Build LoeLM as a globally useful multilingual language model. Nigeria and African languages are important parts of the coverage, but the project is not limited to Nigeria.

## First training languages

Start with a deliberately manageable first group:

- English
- Spanish
- French
- Portuguese
- Arabic
- Chinese (Simplified)
- Hindi
- Yoruba
- Hausa
- Igbo
- Swahili

This is an initial coverage list, not a claim that these languages are already supported well. Expand it after measuring data quality and model performance. Add other languages in later rounds.

## Dataset principles

1. Use only text that is public domain, openly licensed for the intended use, or explicitly provided with permission.
2. Record the source, language, license, access date, and any attribution requirements for every dataset.
3. Exclude private messages, personal records, credentials, customer data, and confidential material.
4. Prefer clean, well-written, representative material over huge quantities of noisy text.
5. Remove exact duplicates, but do not automatically discard legitimate repeated phrases or short examples.
6. Check for encoding errors, broken characters, spam, machine-generated repetition, and harmful or low-quality content.
7. Do not let the largest available language overwhelm smaller languages. Measure token counts per language and use documented sampling weights during training.
8. Keep a separate evaluation set that is not used for gradient updates.

## Language labels

Before combining the corpora, prefix each training document with a consistent language label, for example:

`[LANG=en]\n`
`[LANG=yo]\n`
`[LANG=ar]\n`

Use stable ISO-style language codes. These labels are ordinary text with the current byte-level tokenizer; they do not add special tokenizer tokens.

## Dataset source register

Maintain a CSV or other version-controlled manifest with these fields:

- dataset_name
- source_url
- language_code
- license
- attribution_required
- permitted_use
- date_acquired
- file_name
- notes

Do not add a dataset to training until its license and intended use have been checked.

## Training stages

### Stage 1 — small multilingual prototype

Prepare a small, balanced, legally usable sample across the initial language list. Validate Unicode preservation and inspect samples from every language before training.

### Stage 2 — data quality and coverage

Measure document counts and token counts per language. Review domain coverage, duplicate rates, and quality. Adjust sampling weights so that high-resource languages do not dominate.

### Stage 3 — independent evaluation

Create held-out text for each language. Report loss and perplexity per language, and manually review generated samples with fluent speakers where possible. A low loss alone does not prove useful language ability.

### Stage 4 — scale responsibly

Only increase corpus size, model size, and compute after the small prototype trains reliably and evaluation reveals what needs improvement.

## Important current limitation

The existing LoeLM model is a small randomly initialized research prototype with a byte-level tokenizer. It can represent Unicode text, but that does not guarantee good multilingual understanding or generation. Strong global performance will require much larger high-quality data, more training compute, careful evaluation, and likely later tokenizer and architecture improvements.

## First milestone acceptance checklist

- [ ] Each initial language has at least one verified, permitted text source.
- [ ] The language and license are recorded for every source.
- [ ] Samples display correctly in UTF-8.
- [ ] Language labels are consistently applied.
- [ ] The prepared corpus has documented token counts per language.
- [ ] A separate evaluation corpus is held out.
- [ ] No private or confidential data is included.
