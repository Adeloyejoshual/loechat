# LoeLM Version 1: English and French

## Goal

Build a small bilingual language-model research prototype from randomly initialized
weights. Version 1 focuses on English and French for a global audience.

## Language balance

Use a 50% English / 50% French target when constructing training batches. This is a
sampling target, not a claim that the source collections have equal size or quality.
Keep separate English and French validation and test sets, and report metrics for
each language independently.

## Data requirements

1. Use public-domain text, licences that permit the intended use, or material with
   explicit written permission.
2. Plan for possible future commercial use: do not include non-commercial-only or
   unknown-licence material in the main training corpus.
3. Record dataset name, exact source URL, language, licence, attribution terms,
   acquisition date, filename and review notes in data_sources.csv.
4. Do not assume that every document in a large corpus has the same licence. Review
   document-level terms where the source requires it.
5. Exclude private messages, credentials, customer data and confidential material.
6. Inspect samples for language accuracy, encoding errors, spam, duplicates and
   low-quality content.
7. Keep independent evaluation text that is not used for gradient updates.

## Current downloader

download_data.py reads reviewed rows from data_sources.csv. It accepts English (en)
and French (fr) direct HTTPS .txt sources whose permitted_use is marked commercial
or permission-granted. It rejects unknown/non-commercial use, redirects, non-text
responses, invalid UTF-8, unsafe filenames and files above configured size limits.

The downloader does not crawl websites, extract archives, determine licences, or
download a whole large corpus. A human must verify the source terms and exact
download URL before adding a row. The initial manifest is intentionally empty.

## Training stages

1. Add one verified English source and one verified French source.
2. Download a small sample and inspect the text in both languages.
3. Prepare separate language corpora and record character/token counts.
4. Build balanced training batches and separate per-language validation/test sets.
5. Train a small CPU prototype, then inspect generations with fluent speakers.
6. Scale data, tokenizer and model only after the prototype is reliable.

## Current limitations

The existing LoeLM is a small randomly initialized Transformer with a byte-level
tokenizer. It can encode Unicode text but this does not guarantee bilingual
understanding or useful generation. Strong performance will require substantially
more high-quality data, compute, evaluation and likely tokenizer improvements.
